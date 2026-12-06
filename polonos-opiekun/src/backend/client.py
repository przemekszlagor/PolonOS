"""
D-Bus & Polkit Client for PolonOS Opiekun Control Panel (GUI).
Supports two strict security modes:
1. 'Widok Dziecka' (Unauthenticated Child View): queries ONLY GetMyStatusJson() for the
   currently logged-in user's own remaining screen time. Zero access to other users or blacklists.
2. 'Panel Rodzica' (Authenticated Parent Panel): requires Polkit administrator authorization
   (UnlockAdminSession) before allowing access to GetStateJson(), GetUserProcessesJson(), or mutators.
"""
import os
import pwd
import sys
import glob
import json
import subprocess
import configparser

import dbus

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from daemon.core_manager import OpiekunCoreManager

DBUS_BUS_NAME = "org.polonos.Opiekun1"
DBUS_OBJECT_PATH = "/org/polonos/Opiekun1"
DBUS_INTERFACE = "org.polonos.Opiekun1"


class OpiekunClient:
    """
    Client interface for the Parental Control GUI.
    """

    def __init__(self):
        self._local_core = OpiekunCoreManager()
        # Keep persistent SystemBus connection so D-Bus unique sender name stays consistent
        try:
            self._bus = dbus.SystemBus()
        except Exception:
            self._bus = None
        self.admin_unlocked = (os.geteuid() == 0)
        self._cached_snapshot = None

    def _get_dbus_iface(self):
        if self._bus is None:
            self._bus = dbus.SystemBus()
        proxy = self._bus.get_object(DBUS_BUS_NAME, DBUS_OBJECT_PATH)
        return dbus.Interface(proxy, DBUS_INTERFACE)

    def _run_pkexec_helper(self, args_list: list) -> dict:
        helper_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "daemon", "admin_helper.py")
        )
        cmd = ["pkexec", "/usr/bin/python3", helper_path] + [str(a) for a in args_list]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            out = res.stdout.strip()
            if out:
                for line in reversed(out.splitlines()):
                    line = line.strip()
                    if line.startswith("{") and line.endswith("}"):
                        data = json.loads(line)
                        if data.get("ok"):
                            self.admin_unlocked = True
                            if "snapshot" in data:
                                self._cached_snapshot = data["snapshot"]
                        return data
            if res.returncode != 0:
                err = res.stderr.strip() or "Autoryzacja odrzucona lub anulowana."
                return {"ok": False, "error": err}
            self.admin_unlocked = True
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ------------------------------------------------------------------
    # Child-Safe Mode: Current User's Own Time Status Only
    # ------------------------------------------------------------------
    def is_daemon_running(self) -> bool:
        try:
            iface = self._get_dbus_iface()
            return str(iface.Ping(timeout=2)) == "pong"
        except Exception:
            try:
                res = subprocess.run(
                    ["systemctl", "is-active", "--quiet", "polonos-opiekun-daemon.service"],
                    timeout=2,
                )
                return res.returncode == 0
            except Exception:
                return False

    def get_my_status(self) -> dict:
        """
        Queries ONLY the current logged-in user's own screen-time status.
        Does not expose any other user accounts, blacklists, processes, or logs.
        """
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.GetMyStatusJson(timeout=4))
            data = json.loads(raw)
            if "username" in data:
                return data
        except Exception:
            pass

        # Fallback if daemon is not running yet: only report current user's own identity
        try:
            pw = pwd.getpwuid(os.getuid())
            uname = pw.pw_name
        except Exception:
            uname = os.environ.get("USER", "uzytkownik")

        status = self._local_core.get_user_self_status(uname)
        status["daemon_running"] = self.is_daemon_running()
        return status

    def parent_quick_unlock(self, password: str, action: str = "add_time", minutes: int = 30) -> tuple[bool, str]:
        """
        Used by the fullscreen child Lock Screen (`src/ui/lock_screen.py`) to verify the
        parent's administrator password and immediately grant extra time or unlock for today.
        """
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.ParentQuickUnlock(str(password), str(action), int(minutes), timeout=10))
            res = json.loads(raw)
            if res.get("ok"):
                return True, res.get("message", "Odblokowano.")
            return False, res.get("error", "Nieprawidłowe hasło administratora systemu.")
        except Exception as e:
            return False, f"Błąd komunikacji z usługą PolonOS Opiekun: {e}"

    # ------------------------------------------------------------------
    # Parent Panel Mode: Requires Admin Unlock (Polkit)
    # ------------------------------------------------------------------
    def unlock_admin_session(self) -> tuple[bool, str]:
        if os.geteuid() == 0:
            self.admin_unlocked = True
            return True, ""
        try:
            iface = self._get_dbus_iface()
            ok = bool(iface.UnlockAdminSession(timeout=120))
            if ok:
                self.admin_unlocked = True
                return True, ""
            return False, "Autoryzacja Polkit nie powiodła się lub została anulowana."
        except Exception:
            res = self._run_pkexec_helper(["auth-check"])
            if res.get("ok"):
                self.admin_unlocked = True
                return True, ""
            return False, res.get("error", "Brak autoryzacji administratora.")

    def lock_admin_session(self):
        self.admin_unlocked = False
        self._cached_snapshot = None
        try:
            iface = self._get_dbus_iface()
            iface.LockAdminSession(timeout=2)
        except Exception:
            pass

    def get_state_snapshot(self) -> dict:
        """
        Returns full system state for the Parent Panel.
        Only called when `self.admin_unlocked` is True.
        """
        if not self.admin_unlocked:
            return {"users": [], "logs": [], "daemon_running": self.is_daemon_running()}

        try:
            iface = self._get_dbus_iface()
            raw = str(iface.GetStateJson(timeout=5))
            data = json.loads(raw)
            data["daemon_running"] = True
            self._cached_snapshot = data
            return data
        except dbus.DBusException as e:
            if "NotAuthorized" in str(e):
                self.admin_unlocked = False
                return {"users": [], "logs": [], "daemon_running": True}
        except Exception:
            pass

        if self._cached_snapshot is not None:
            self._cached_snapshot["daemon_running"] = self.is_daemon_running()
            return self._cached_snapshot

        snapshot = self._local_core.get_full_snapshot()
        snapshot["daemon_running"] = self.is_daemon_running()
        return snapshot

    def get_user_processes(self, username: str) -> list:
        if not self.admin_unlocked:
            return []
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.GetUserProcessesJson(username, timeout=5))
            data = json.loads(raw)
            return data.get("processes", [])
        except Exception:
            return self._local_core.get_user_processes(username)

    # ------------------------------------------------------------------
    # Administrative Mutators (D-Bus + Polkit -> pkexec fallback)
    # ------------------------------------------------------------------
    def set_user_config(self, username: str, cfg: dict) -> tuple[bool, str]:
        cfg_json = json.dumps(cfg, ensure_ascii=False)
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.SetUserConfig(username, cfg_json, timeout=120))
            res = json.loads(raw)
            if res.get("ok"):
                self.admin_unlocked = True
                return True, ""
            return False, res.get("error", "Nieznany błąd zapisu konfiguracji.")
        except dbus.DBusException as e:
            if "NotAuthorized" in str(e):
                return False, "Brak autoryzacji administratora (Polkit)."
            res = self._run_pkexec_helper(["set-config", "--user", username, "--json", cfg_json])
            return bool(res.get("ok")), res.get("error", "")
        except Exception:
            res = self._run_pkexec_helper(["set-config", "--user", username, "--json", cfg_json])
            return bool(res.get("ok")), res.get("error", "")

    def add_bonus_time(self, username: str, minutes: int) -> tuple[bool, str]:
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.AddBonusTime(username, int(minutes), timeout=120))
            res = json.loads(raw)
            if res.get("ok"):
                self.admin_unlocked = True
                return True, ""
            return False, res.get("error", "Nie udało się zmienić czasu.")
        except dbus.DBusException as e:
            if "NotAuthorized" in str(e):
                return False, "Brak autoryzacji administratora (Polkit)."
            res = self._run_pkexec_helper(["add-bonus", "--user", username, "--minutes", str(minutes)])
            return bool(res.get("ok")), res.get("error", "")
        except Exception:
            res = self._run_pkexec_helper(["add-bonus", "--user", username, "--minutes", str(minutes)])
            return bool(res.get("ok")), res.get("error", "")

    def reset_today_usage(self, username: str) -> tuple[bool, str]:
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.ResetTodayUsage(username, timeout=120))
            res = json.loads(raw)
            if res.get("ok"):
                self.admin_unlocked = True
                return True, ""
            return False, res.get("error", "Nie udało się zresetować licznika.")
        except dbus.DBusException as e:
            if "NotAuthorized" in str(e):
                return False, "Brak autoryzacji administratora (Polkit)."
            res = self._run_pkexec_helper(["reset-usage", "--user", username])
            return bool(res.get("ok")), res.get("error", "")
        except Exception:
            res = self._run_pkexec_helper(["reset-usage", "--user", username])
            return bool(res.get("ok")), res.get("error", "")

    def force_logout_user(self, username: str) -> tuple[bool, str]:
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.ForceLogoutUser(username, timeout=120))
            res = json.loads(raw)
            if res.get("ok"):
                self.admin_unlocked = True
                return True, ""
            return False, res.get("error", "Nie udało się wylogować użytkownika.")
        except dbus.DBusException as e:
            if "NotAuthorized" in str(e):
                return False, "Brak autoryzacji administratora (Polkit)."
            res = self._run_pkexec_helper(["force-logout", "--user", username])
            return bool(res.get("ok")), res.get("error", "")
        except Exception:
            res = self._run_pkexec_helper(["force-logout", "--user", username])
            return bool(res.get("ok")), res.get("error", "")

    def kill_user_process(self, username: str, pid: int, add_to_blacklist: bool = False) -> tuple[bool, str]:
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.KillUserProcess(username, int(pid), bool(add_to_blacklist), timeout=120))
            res = json.loads(raw)
            if res.get("ok"):
                self.admin_unlocked = True
                return True, ""
            return False, res.get("error", "Nie udało się zakończyć procesu.")
        except dbus.DBusException as e:
            if "NotAuthorized" in str(e):
                return False, "Brak autoryzacji administratora (Polkit)."
            args = ["kill-process", "--user", username, "--pid", str(pid)]
            if add_to_blacklist:
                args.append("--blacklist")
            res = self._run_pkexec_helper(args)
            return bool(res.get("ok")), res.get("error", "")
        except Exception:
            args = ["kill-process", "--user", username, "--pid", str(pid)]
            if add_to_blacklist:
                args.append("--blacklist")
            res = self._run_pkexec_helper(args)
            return bool(res.get("ok")), res.get("error", "")

    def clear_logs(self) -> tuple[bool, str]:
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.ClearLogs(timeout=120))
            res = json.loads(raw)
            if res.get("ok"):
                self.admin_unlocked = True
                return True, ""
            return False, res.get("error", "Nie udało się wyczyścić dziennika.")
        except dbus.DBusException as e:
            if "NotAuthorized" in str(e):
                return False, "Brak autoryzacji administratora (Polkit)."
            res = self._run_pkexec_helper(["clear-logs"])
            return bool(res.get("ok")), res.get("error", "")
        except Exception:
            res = self._run_pkexec_helper(["clear-logs"])
            return bool(res.get("ok")), res.get("error", "")

    def create_child_user(self, username: str, fullname: str, password: str) -> tuple[bool, str]:
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.CreateChildUser(username, fullname, password, timeout=120))
            res = json.loads(raw)
            if res.get("ok"):
                self.admin_unlocked = True
                return True, ""
            return False, res.get("error", "Nie udało się utworzyć konta.")
        except dbus.DBusException as e:
            if "NotAuthorized" in str(e):
                return False, "Brak autoryzacji administratora (Polkit)."
            res = self._run_pkexec_helper([
                "create-user",
                "--user", username,
                "--fullname", fullname,
                "--password", password,
            ])
            return bool(res.get("ok")), res.get("error", "")
        except Exception:
            res = self._run_pkexec_helper([
                "create-user",
                "--user", username,
                "--fullname", fullname,
                "--password", password,
            ])
            return bool(res.get("ok")), res.get("error", "")

    def start_daemon_service(self) -> tuple[bool, str]:
        res = self._run_pkexec_helper(["start-daemon"])
        return bool(res.get("ok")), res.get("error", "")

    def get_user_day_activity(self, username: str, day_str: str = "") -> dict:
        if not self.admin_unlocked:
            return {"username": username, "date": day_str, "available_days": [], "apps": [], "web": []}
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.GetUserActivityJson(username, day_str or "", timeout=8))
            data = json.loads(raw)
            if data.get("ok"):
                return data
        except Exception:
            pass
        try:
            return self._local_core.get_user_day_activity(username, day_str)
        except Exception:
            return {"username": username, "date": day_str, "available_days": [], "apps": [], "web": []}

    def delete_user_activity(
        self,
        username: str,
        day_str: str,
        target: str,
        item_ids: list | None = None,
    ) -> tuple[bool, str]:
        ids_json = json.dumps(item_ids or [], ensure_ascii=False)
        try:
            iface = self._get_dbus_iface()
            raw = str(iface.DeleteUserActivity(username, day_str or "", target, ids_json, timeout=30))
            res = json.loads(raw)
            if res.get("ok"):
                self.admin_unlocked = True
                return True, ""
            return False, res.get("error", "Nie udało się usunąć wpisów aktywności.")
        except dbus.DBusException as e:
            if "NotAuthorized" in str(e):
                return False, "Brak autoryzacji administratora (Polkit)."
            res = self._run_pkexec_helper([
                "delete-activity",
                "--user", username,
                "--day", day_str or "",
                "--target", target,
                "--ids-json", ids_json,
            ])
            return bool(res.get("ok")), res.get("error", "")
        except Exception:
            res = self._run_pkexec_helper([
                "delete-activity",
                "--user", username,
                "--day", day_str or "",
                "--target", target,
                "--ids-json", ids_json,
            ])
            return bool(res.get("ok")), res.get("error", "")



def get_installed_desktop_apps() -> list:
    """
    Scans /usr/share/applications for installed desktop programs and returns
    a sorted list of dicts: {'name': str, 'binary': str, 'icon': str, 'desktop_file': str}.
    """
    apps = {}
    search_dirs = [
        "/usr/share/applications",
        "/usr/local/share/applications",
        "/var/lib/flatpak/exports/share/applications",
        "/var/lib/snapd/desktop/applications",
    ]
    skip_binaries = {"polonos-opiekun", "sh", "bash", "env", "pkexec", "xdg-open", "false", "true"}

    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for path in glob.glob(os.path.join(d, "*.desktop")):
            cp = configparser.ConfigParser(interpolation=None)
            try:
                cp.read(path, encoding="utf-8")
                if "Desktop Entry" not in cp:
                    continue
                sec = cp["Desktop Entry"]
                if sec.get("NoDisplay", "false").lower() == "true":
                    continue
                if sec.get("Hidden", "false").lower() == "true":
                    continue
                if sec.get("Type", "Application") != "Application":
                    continue

                name = sec.get("Name[pl]") or sec.get("Name") or ""
                exec_cmd = sec.get("Exec") or ""
                icon = sec.get("Icon") or "application-x-executable"
                if not name or not exec_cmd:
                    continue

                tokens = exec_cmd.strip().split()
                binary = ""
                for tok in tokens:
                    if "=" in tok or tok in ("env", "/usr/bin/env"):
                        continue
                    base = os.path.basename(tok.strip("\"'"))
                    if base:
                        binary = base.lower()
                        break

                if not binary or binary in skip_binaries or binary.startswith("%"):
                    continue

                if binary not in apps:
                    apps[binary] = {
                        "name": name.strip(),
                        "binary": binary,
                        "icon": icon.strip(),
                    }
            except Exception:
                continue

    result = list(apps.values())
    result.sort(key=lambda x: x["name"].lower())
    return result
