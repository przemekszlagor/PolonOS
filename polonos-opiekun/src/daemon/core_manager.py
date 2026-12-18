"""
Core Parental Control Engine for PolonOS Opiekun.
Manages user discovery, configuration persistence, daily screen-time tracking,
session termination (loginctl), process blacklisting (psutil), and desktop notifications.
"""
import os
import pwd
import grp
import json
import time
import shutil
import signal
import subprocess
import threading
from datetime import datetime
import psutil
try:
    from .activity_tracker import ActivityTracker
    from .web_blocker import WebBlockerManager
except ImportError:
    from daemon.activity_tracker import ActivityTracker
    from daemon.web_blocker import WebBlockerManager

CONFIG_DIR = "/etc/polonos-opiekun"
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
STATE_DIR = "/var/lib/polonos-opiekun"
STATE_FILE = os.path.join(STATE_DIR, "state.json")

# Critical desktop/system processes that must never be killed by app blacklist
PROTECTED_PROCESSES = {
    "systemd", "(sd-pam)", "dbus-daemon", "dbus-broker", "dbus-launch",
    "pipewire", "pipewire-pulse", "wireplumber", "pulseaudio",
    "xorg", "xwayland", "sddm", "sddm-helper", "gdm", "gdm-session-worker", "lightdm",
    "kwin_x11", "kwin_wayland", "plasmashell", "ksmserver", "kded5", "kded6",
    "startplasma-x11", "startplasma-wayland", "xdg-desktop-portal", "xdg-document-portal",
    "xdg-permission-store", "polkit-kde-authentication-agent-1", "lxqt-policykit-agent",
    "gnome-shell", "gnome-session", "gnome-session-binary", "gsd-power", "gsd-media-keys",
    "xfce4-session", "xfwm4", "xfce4-panel", "xfdesktop", "Thunar",
    "cinnamon", "cinnamon-session", "cinnamon-launcher", "Muffin",
    "mate-session", "marco", "mate-panel",
    "dconf-service", "gvfsd", "gvfsd-fuse", "at-spi-bus-launcher", "at-spi2-registryd",
    "ssh-agent", "gpg-agent", "kwalletd5", "kwalletd6", "gnome-keyring-daemon",
    "notify-osd", "dunst", "Loginctl"
}

DEFAULT_USER_CONFIG = {
    "enabled": False,
    "account_locked": False,
    "time_limit_enabled": True,
    "use_weekend_schedule": False,
    "daily_limit_minutes": 120,
    "weekday_limit_minutes": 120,
    "weekend_limit_minutes": 180,
    "allowed_hours_enabled": False,
    "allowed_start": "08:00",
    "allowed_end": "20:00",
    "data_limit_enabled": False,
    "daily_data_limit_mb": 1024,
    "blocked_apps": [],
    "web_block_enabled": True,
    "blocked_sites": [],
    "blocked_keywords": [],
    "blocked_redirect_url": "",
    "notify_warnings": True,
}


def ensure_directories():
    """Ensure configuration and state directories exist with root-only 0700 permissions."""
    try:
        os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
        os.makedirs(STATE_DIR, mode=0o700, exist_ok=True)
        os.chmod(CONFIG_DIR, 0o700)
        os.chmod(STATE_DIR, 0o700)
    except OSError:
        pass


class OpiekunCoreManager:
    """
    Core manager handling configuration, state persistence, active sessions,
    process monitoring, and enforcement actions.
    """

    def __init__(self):
        ensure_directories()
        self.config = self.load_config()
        self.state = self.load_state()
        self.activity_tracker = ActivityTracker()
        self.web_blocker = WebBlockerManager(self)
        self._seen_blocked_web_ids = set()
        self._last_tick_time = time.time()
        self._recent_kill_Timestamps = {}  # (username, app_name) -> timestamp
        self._last_iptables_counters = {}  # uid -> total_bytes_snapshot
        self._last_system_net_bytes = self._read_system_net_bytes()
        self._last_net_check_time = 0.0
        self._last_logout_attempt = {}     # username -> timestamp (cooldown to prevent overlapping logouts)
        self._user_online_since = {}       # username -> timestamp when session first became active
        self._last_lockscreen_spawn = {}   # username -> timestamp
        self._quota_base_used = {}         # uid -> used_bytes snapshot when nft quota was created
        self._quota_limit_bytes = {}       # uid -> limit_bytes configured in nft quota
        self._flush_all_firewall_blocks()

    def _flush_all_firewall_blocks(self):
        """
        Ensures any stale nftables/iptables block rules from previous sessions or days
        are cleaned up on daemon startup or date rollover. Active rules are re-applied in step().
        """
        if os.geteuid() != 0:
            return
        nft_bin = "/usr/sbin/nft" if os.path.exists("/usr/sbin/nft") else shutil.which("nft")
        if nft_bin:
            try:
                subprocess.run([nft_bin, "delete", "table", "inet", "polonos_opiekun"], capture_output=True, timeout=2)
            except Exception:
                pass
        self._quota_base_used.clear()
        self._quota_limit_bytes.clear()
        try:
            for p in pwd.getpwall():
                if 1000 <= p.pw_uid < 60000:
                    self.set_user_internet_blocked(p.pw_uid, False)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Configuration & State Persistence
    # ------------------------------------------------------------------
    def load_config(self) -> dict:
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and "users" in data:
                    return data
            except Exception as e:
                print(f"[PolonOS Opiekun] Błąd odczytu {CONFIG_FILE}: {e}")
        return {"users": {}}

    def save_config(self):
        ensure_directories()
        tmp_file = CONFIG_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)
        os.chmod(tmp_file, 0o600)
        os.replace(tmp_file, CONFIG_FILE)

    def load_state(self) -> dict:
        today = datetime.now().strftime("%Y-%m-%d")
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    if data.get("date") != today:
                        # Reset daily usage counters for the new day
                        data["date"] = today
                        for u_state in data.get("users", {}).values():
                            u_state["used_seconds"] = 0.0
                            u_state["bonus_minutes"] = 0
                            u_state["warnings_sent"] = []
                            u_state["used_data_bytes"] = 0
                            u_state["data_warnings_sent"] = []
                            u_state["data_blocked"] = False
                    data.setdefault("users", {})
                    data.setdefault("logs", [])
                    return data
            except Exception as e:
                print(f"[PolonOS Opiekun] Błąd odczytu {STATE_FILE}: {e}")
        return {"date": today, "users": {}, "logs": []}

    def save_state(self):
        try:
            ensure_directories()
            tmp_file = STATE_FILE + ".tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2, ensure_ascii=False)
            os.chmod(tmp_file, 0o600)
            os.replace(tmp_file, STATE_FILE)
        except OSError:
            pass
        except Exception as e:
            print(f"[PolonOS Opiekun] Błąd zapisu stanu: {e}")

    def add_log(self, message: str, level: str = "INFO", username: str = ""):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = {
            "timestamp": now_str,
            "level": level,
            "username": username,
            "message": message,
        }
        logs = self.state.setdefault("logs", [])
        logs.insert(0, entry)
        # Keep last 200 log entries
        if len(logs) > 200:
            del logs[200:]
        self.save_state()

    def get_user_config(self, username: str) -> dict:
        u_cfg = dict(DEFAULT_USER_CONFIG)
        saved = self.config.get("users", {}).get(username, {})
        if isinstance(saved, dict):
            u_cfg.update(saved)
        # Normalize blocked_apps, blocked_sites, blocked_keywords
        u_cfg["blocked_apps"] = sorted(
            list({str(x).strip().lower() for x in u_cfg.get("blocked_apps", []) if str(x).strip()})
        )
        u_cfg["blocked_sites"] = sorted(
            list({str(x).strip().lower() for x in u_cfg.get("blocked_sites", []) if str(x).strip()})
        )
        u_cfg["blocked_keywords"] = [
            str(x).strip() for x in u_cfg.get("blocked_keywords", []) if str(x).strip()
        ]
        u_cfg["blocked_redirect_url"] = str(u_cfg.get("blocked_redirect_url", "") or "").strip()
        return u_cfg

    def get_user_state(self, username: str) -> dict:
        today = datetime.now().strftime("%Y-%m-%d")
        if self.state.get("date") != today:
            self.state["date"] = today
            for u_st in self.state.get("users", {}).values():
                u_st["used_seconds"] = 0.0
                u_st["bonus_minutes"] = 0
                u_st["warnings_sent"] = []
                u_st["used_data_bytes"] = 0
                u_st["data_warnings_sent"] = []
                u_st["data_blocked"] = False
            self.add_log("Rozpoczęto nowy dzień – zresetowano dzienne liczniki czasu i transferu danych.", "INFO")

        users_state = self.state.setdefault("users", {})
        if username not in users_state:
            users_state[username] = {
                "used_seconds": 0.0,
                "bonus_minutes": 0,
                "warnings_sent": [],
                "used_data_bytes": 0,
                "data_warnings_sent": [],
                "data_blocked": False,
                "last_seen": None,
            }
        else:
            users_state[username].setdefault("used_data_bytes", 0)
            users_state[username].setdefault("data_warnings_sent", [])
            users_state[username].setdefault("data_blocked", False)
        return users_state[username]

    # ------------------------------------------------------------------
    # System Accounts & Active Sessions Discovery
    # ------------------------------------------------------------------
    def get_admin_users(self) -> set:
        """
        Returns the set of usernames that have root/sudo/administrator privileges.
        These accounts belong to parents/administrators and must never be restricted.
        """
        admin_users = {"root"}
        for grp_name in ("sudo", "wheel", "admin", "root"):
            try:
                g = grp.getgrnam(grp_name)
                admin_users.update(g.gr_mem)
            except KeyError:
                pass
        for p in pwd.getpwall():
            if p.pw_uid == 0 or p.pw_gid == 0:
                admin_users.add(p.pw_name)
        return admin_users

    def is_admin_user(self, username: str) -> bool:
        if not username or username == "root":
            return True
        return username in self.get_admin_users()

    def get_system_human_users(self) -> list:
        """
        Returns only non-admin human user accounts on the system (UID >= 1000 and < 60000).
        Root and parent/administrator (sudo/wheel) accounts are excluded so they never
        have parental control restrictions applied to them.
        """
        admin_users = self.get_admin_users()
        active_users = self.get_logged_in_users()
        users_list = []

        for p in pwd.getpwall():
            # Rule 1 compliance: live user is UID 999, human accounts are 1000..59999
            if 1000 <= p.pw_uid < 60000 and p.pw_name != "nobody":
                if p.pw_name in admin_users:
                    # Parent / administrator account: never include in restricted accounts
                    continue
                shell = p.pw_shell or ""
                if shell.endswith(("nologin", "false", "sync")):
                    continue
                fullname = p.pw_gecos.split(",")[0].strip() if p.pw_gecos else p.pw_name
                if not fullname:
                    fullname = p.pw_name

                u_cfg = self.get_user_config(p.pw_name)
                u_state = self.get_user_state(p.pw_name)

                eff_limit_min = self.get_effective_limit_minutes(u_cfg, u_state)
                used_sec = float(u_state.get("used_seconds", 0.0))
                rem_sec = max(0.0, (eff_limit_min * 60.0) - used_sec) if u_cfg.get("time_limit_enabled", True) else -1.0
                used_bytes = int(u_state.get("used_data_bytes", 0))
                used_mb = round(used_bytes / (1024.0 * 1024.0), 1)
                limit_mb = int(u_cfg.get("daily_data_limit_mb", 1024))

                users_list.append({
                    "username": p.pw_name,
                    "uid": p.pw_uid,
                    "fullname": fullname,
                    "home": p.pw_dir,
                    "is_admin": False,
                    "is_online": p.pw_name in active_users,
                    "config": u_cfg,
                    "used_seconds": int(used_sec),
                    "bonus_minutes": int(u_state.get("bonus_minutes", 0)),
                    "effective_limit_minutes": eff_limit_min,
                    "remaining_seconds": int(rem_sec) if rem_sec >= 0 else -1,
                    "used_data_bytes": used_bytes,
                    "used_data_mb": used_mb,
                    "daily_data_limit_mb": limit_mb,
                    "data_limit_enabled": bool(u_cfg.get("data_limit_enabled", False)),
                    "data_blocked": bool(u_state.get("data_blocked", False)),
                    "last_seen": u_state.get("last_seen"),
                })

        users_list.sort(key=lambda u: (not u["config"]["enabled"], u["username"]))
        return users_list

    def _list_logind_sessions(self) -> tuple[bool, list[dict]]:
        """
        Queries `loginctl` for all sessions and their detailed properties
        (Name, State, Type, Class, Closing, Leader).
        Returns (loginctl_succeeded, list_of_session_dicts).
        Caches result for 3.5 seconds to avoid spawning repeated loginctl subprocesses within the same daemon tick.
        """
        now = time.time()
        cached_ts = getattr(self, "_logind_cache_ts", 0.0)
        if now - cached_ts < 3.5 and hasattr(self, "_logind_cache_val"):
            return self._logind_cache_val

        sessions = []
        try:
            res = subprocess.run(
                ["loginctl", "list-sessions", "--no-legend"],
                capture_output=True, text=True, timeout=3
            )
            if res.returncode != 0:
                self._logind_cache_ts = now
                self._logind_cache_val = (False, [])
                return False, []

            for line in res.stdout.strip().splitlines():
                parts = line.split()
                if not parts:
                    continue
                session_id = parts[0]
                fallback_user = parts[2] if len(parts) >= 3 else ""
                s_info = subprocess.run(
                    [
                        "loginctl", "show-session", session_id,
                        "-p", "Name", "-p", "State", "-p", "Type",
                        "-p", "Class", "-p", "Closing", "-p", "Leader",
                    ],
                    capture_output=True, text=True, timeout=2
                )
                props = {"Id": session_id, "Name": fallback_user}
                if s_info.returncode == 0:
                    for s_line in s_info.stdout.strip().splitlines():
                        if "=" in s_line:
                            k, v = s_line.split("=", 1)
                            props[k.strip()] = v.strip()
                sessions.append(props)
            self._logind_cache_ts = now
            self._logind_cache_val = (True, sessions)
            return True, sessions
        except Exception:
            self._logind_cache_ts = now
            self._logind_cache_val = (False, [])
            return False, []

    def get_active_user_session_ids(self, username: str) -> list[str]:
        """
        Returns active/online graphical or TTY login session IDs for `username`
        (strictly `Class=user` and `Closing!=yes`, ignoring systemd manager/background scopes).
        """
        ok, sessions = self._list_logind_sessions()
        if not ok:
            return []
        ids = []
        for s in sessions:
            if s.get("Name") != username:
                continue
            s_class = s.get("Class", "user")
            s_state = s.get("State", "")
            s_type = s.get("Type", "")
            s_closing = s.get("Closing", "no")
            if s_closing == "yes":
                continue
            if s_class not in ("user", ""):
                continue
            if s_state in ("active", "online") and s_type in ("x11", "wayland", "tty", "mir"):
                ids.append(s["Id"])
        return ids

    def get_logged_in_users(self) -> set:
        """
        Determines which users currently have an active desktop/TTY session on the computer.
        Uses `loginctl` (`Class=user`, `State=active/online`, `Closing=no`) and only falls back
        to `psutil.users()` if `loginctl` itself is unavailable.
        """
        online = set()
        ok, sessions = self._list_logind_sessions()
        if ok:
            for s in sessions:
                user_name = s.get("Name", "")
                if not user_name:
                    continue
                s_class = s.get("Class", "user")
                s_state = s.get("State", "")
                s_type = s.get("Type", "")
                s_closing = s.get("Closing", "no")
                if s_closing == "yes":
                    continue
                if s_class not in ("user", ""):
                    continue
                if s_state in ("active", "online") and s_type in ("x11", "wayland", "tty", "mir"):
                    online.add(user_name)
            return online

        try:
            for u in psutil.users():
                if u.name:
                    online.add(u.name)
        except Exception:
            pass

        return online

    def get_effective_limit_minutes(self, u_cfg: dict, u_state: dict) -> int:
        is_weekend = datetime.now().weekday() >= 5
        if u_cfg.get("use_weekend_schedule", False):
            base = int(u_cfg.get("weekend_limit_minutes", 180) if is_weekend else u_cfg.get("weekday_limit_minutes", 120))
        else:
            base = int(u_cfg.get("daily_limit_minutes", 120))
        bonus = int(u_state.get("bonus_minutes", 0))
        return max(0, base + bonus)

    @staticmethod
    def is_within_allowed_hours(start_str: str, end_str: str) -> bool:
        try:
            now = datetime.now()
            now_mins = now.hour * 60 + now.minute
            sh, sm = [int(x) for x in start_str.split(":", 1)]
            eh, em = [int(x) for x in end_str.split(":", 1)]
            start_mins = sh * 60 + sm
            end_mins = eh * 60 + em
            if start_mins <= end_mins:
                return start_mins <= now_mins < end_mins
            else:
                # Overnight window (e.g. 22:00 to 06:00)
                return now_mins >= start_mins or now_mins < end_mins
        except Exception:
            return True

    # ------------------------------------------------------------------
    # Notifications & Enforcement Actions
    # ------------------------------------------------------------------
    def send_user_notification(self, username: str, title: str, body: str, urgency: str = "normal"):
        """
        Sends a desktop notification to a logged-in user's graphical session (X11/Wayland/D-Bus).
        Works universally across KDE, GNOME, XFCE, Cinnamon, MATE, etc.
        """
        if not shutil.which("notify-send"):
            return
        try:
            pw = pwd.getpwnam(username)
            uid = pw.pw_uid
            runtime_dir = f"/run/user/{uid}"
            bus_path = f"{runtime_dir}/bus"

            env = os.environ.copy()
            env["HOME"] = pw.pw_dir
            env["USER"] = username
            env["LOGNAME"] = username
            env["XDG_RUNTIME_DIR"] = runtime_dir
            if os.path.exists(bus_path):
                env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={bus_path}"

            icon_path = "/usr/share/pixmaps/polonos-opiekun.png"
            if not os.path.exists(icon_path):
                icon_path = "security-high"

            cmd = [
                "runuser", "-u", username, "--",
                "notify-send",
                "-a", "PolonOS Opiekun",
                "-u", urgency,
                "-i", icon_path,
                title,
                body,
            ]
            subprocess.Popen(
                cmd,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception as e:
            print(f"[PolonOS Opiekun] Nie udało się wysłać powiadomienia do {username}: {e}")

    def _get_user_desktop_env(self, username: str, uid: int) -> dict:
        """
        Extracts the exact graphical environment variables (DISPLAY, WAYLAND_DISPLAY,
        XAUTHORITY, XDG_RUNTIME_DIR, DBUS_SESSION_BUS_ADDRESS, QT_QPA_PLATFORM)
        from the user's running desktop shell process (plasmashell / kwin / gnome-shell / xfce4-session).
        """
        env = os.environ.copy()
        try:
            pw = pwd.getpwnam(username)
            env["HOME"] = pw.pw_dir
            env["USER"] = username
            env["LOGNAME"] = username
        except Exception:
            pass
        runtime_dir = f"/run/user/{uid}"
        env["XDG_RUNTIME_DIR"] = runtime_dir
        if os.path.exists(f"{runtime_dir}/bus"):
            env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={runtime_dir}/bus"
        env.setdefault("DISPLAY", ":0")

        desktop_Anchor_names = {
            "plasmashell", "kwin_wayland", "kwin_x11", "startplasma-wayland",
            "startplasma-x11", "gnome-shell", "xfce4-session", "cinnamon", "mate-session"
        }
        for proc in psutil.process_iter(["pid", "name", "username"]):
            try:
                if proc.info.get("username") != username:
                    continue
                pname = (proc.info.get("name") or "").strip().lower()
                if pname in desktop_Anchor_names:
                    p_env = proc.environ()
                    for k in (
                        "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY",
                        "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
                        "XDG_SESSION_TYPE", "XDG_CURRENT_DESKTOP", "QT_QPA_PLATFORM",
                    ):
                        if k in p_env and p_env[k]:
                            env[k] = p_env[k]
                    break
            except Exception:
                continue
        return env

    def is_lock_screen_running(self, username: str) -> bool:
        for proc in psutil.process_iter(["pid", "username", "cmdline"]):
            try:
                if proc.info.get("username") != username:
                    continue
                cmdline = " ".join(proc.info.get("cmdline") or [])
                if "lock_screen.py" in cmdline:
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return False

    def stop_lock_screen(self, username: str):
        for proc in psutil.process_iter(["pid", "username", "cmdline"]):
            try:
                if proc.info.get("username") != username:
                    continue
                cmdline = " ".join(proc.info.get("cmdline") or [])
                if "lock_screen.py" in cmdline:
                    proc.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

    def close_child_user_apps_on_lockdown(self, username: str, extra_blocked: list | None = None):
        """
        Closes active user-facing applications (browsers, games, communicators, media players)
        when the child's screen is locked so nothing continues playing or running behind the lock screen,
        without touching any KDE Plasma / X11 / Wayland / SDDM system processes.
        """
        lockdown_targets = {
            "firefox", "firefox-bin", "firefox-esr", "librewolf", "waterfox", "floorp",
            "chromium", "chromium-browser", "chrome", "google-chrome", "brave", "opera",
            "vivaldi", "vivaldi-bin", "msedge", "epiphany", "falkon",
            "steam", "lutris", "heroic", "minetest", "luanti", "minecraft-launcher", "java",
            "discord", "vesktop", "telegram-desktop", "signal-desktop", "whatsapp-for-linux",
            "caprine", "element-desktop", "skypeforlinux", "teams-for-linux", "zoom",
            "vlc", "mpv", "totem", "celluloid", "elisa", "rhythmbox", "spotify",
            "wine", "wine64", "wineserver", "prismlauncher", "retroarch",
        }
        if extra_blocked:
            for b in extra_blocked:
                if b and b.strip():
                    lockdown_targets.add(b.strip().lower())

        for proc in psutil.process_iter(["pid", "name", "exe", "cmdline", "username"]):
            try:
                pinfo = proc.info
                if pinfo.get("username") != username:
                    continue
                pname = (pinfo.get("name") or "").strip().lower()
                if not pname or pname in PROTECTED_PROCESSES:
                    continue
                cmdline_str = " ".join(pinfo.get("cmdline") or [])
                if "lock_screen.py" in cmdline_str or "polonos-opiekun" in cmdline_str:
                    continue
                exe_base = os.path.basename(pinfo.get("exe") or "").strip().lower()
                if pname in lockdown_targets or exe_base in lockdown_targets:
                    proc.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

    def enforce_screen_lockdown(self, username: str, uid: int, reason_code: str, reason_log: str):
        """
        Blocks the child's account in-session using the Fullscreen Lock Screen (`lock_screen.py`)
        and closes active user apps, WITHOUT killing the display server or SDDM session.
        """
        if uid < 1000:
            return
        now = time.time()

        # Respect 20-second grace window when the child clicks 'Wyloguj z konta dziecka' on the lock screen
        grace_file = f"/tmp/.opiekun_logout_grace_{uid}"
        if os.path.exists(grace_file):
            try:
                with open(grace_file, "r", encoding="utf-8") as f:
                    ts = float(f.read().strip() or "0")
                if now - ts < 20.0:
                    return
            except Exception:
                pass

        # Close browsers, games, media players, and communicators
        u_cfg = self.get_user_config(username)
        self.close_child_user_apps_on_lockdown(username, u_cfg.get("blocked_apps", []))

        # Spawn fullscreen lock screen inside child's session if not already running
        if not self.is_lock_screen_running(username):
            if now - self._last_lockscreen_spawn.get(username, 0.0) >= 2.5:
                self._last_lockscreen_spawn[username] = now
                self.add_log(reason_log, "WARN", username=username)
                env = self._get_user_desktop_env(username, uid)
                lock_script = "/opt/polonos-opiekun/src/ui/lock_screen.py"
                if not os.path.exists(lock_script):
                    lock_script = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "ui", "lock_screen.py"))
                py_bin = "/opt/polonos-opiekun/.venv/bin/python3"
                if not os.path.exists(py_bin):
                    py_bin = "/usr/bin/python3"
                try:
                    subprocess.Popen(
                        ["runuser", "-u", username, "--", py_bin, lock_script],
                        env=env,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                except Exception as e:
                    print(f"[PolonOS Opiekun] Błąd uruchamiania ekranu blokady dla {username}: {e}")

    def terminate_user_sessions(self, username: str, reason: str, async_mode: bool = False):
        """
        Cleanly requests native desktop logout (or activates fullscreen screen lock)
        without ever forcefully killing KWin/Xorg/user@uid.service or switching VTs.
        """
        now = time.time()
        if now - self._last_logout_attempt.get(username, 0.0) < 5.0:
            return
        self._last_logout_attempt[username] = now

        self.add_log(reason, "WARN", username=username)

        uid = -1
        try:
            pw = pwd.getpwnam(username)
            uid = pw.pw_uid
        except Exception:
            return

        if uid < 1000:
            return

        # Write grace file and close lock screen so KDE can log out cleanly without interference
        try:
            with open(f"/tmp/.opiekun_logout_grace_{uid}", "w", encoding="utf-8") as f:
                f.write(str(now))
        except Exception:
            pass
        self.stop_lock_screen(username)

        env = self._get_user_desktop_env(username, uid)
        qdbus_bin = (
            shutil.which("qdbus6")
            or shutil.which("qdbus")
            or "/usr/lib/qt6/bin/qdbus"
            or "/usr/bin/qdbus"
        )
        dbus_cmds = []
        if qdbus_bin and os.path.exists(qdbus_bin):
            dbus_cmds.append(["runuser", "-u", username, "--", qdbus_bin, "org.kde.Shutdown", "/Shutdown", "logout"])
            dbus_cmds.append(["runuser", "-u", username, "--", qdbus_bin, "org.kde.ksmserver", "/KSMServer", "logout", "0", "0", "2"])
        if shutil.which("dbus-send"):
            dbus_cmds.extend([
                ["runuser", "-u", username, "--", "dbus-send", "--session", "--type=method_call",
                 "--dest=org.kde.Shutdown", "/Shutdown", "org.kde.Shutdown.logout"],
                ["runuser", "-u", username, "--", "dbus-send", "--session", "--type=method_call",
                 "--dest=org.kde.ksmserver", "/KSMServer", "org.kde.KSMServerInterface.logout",
                 "int32:0", "int32:0", "int32:2"],
                ["runuser", "-u", username, "--", "dbus-send", "--session", "--type=method_call",
                 "--dest=org.gnome.SessionManager", "/org/gnome/SessionManager",
                 "org.gnome.SessionManager.Logout", "uint32:1"],
                ["runuser", "-u", username, "--", "dbus-send", "--session", "--type=method_call",
                 "--dest=org.xfce.SessionManager", "/org/xfce/SessionManager",
                 "org.xfce.Session.Manager.Logout", "boolean:false", "boolean:false"],
            ])
        for dcmd in dbus_cmds:
            try:
                subprocess.Popen(dcmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass

    def enforce_process_blacklist(self, username: str, blocked_apps: list):
        """
        Monitors all processes of `username` via `psutil` and terminates any matching `blocked_apps`.
        """
        if not blocked_apps:
            return

        blocked_set = {app.strip().lower() for app in blocked_apps if app.strip()}
        if not blocked_set:
            return

        now = time.time()

        for proc in psutil.process_iter(["pid", "name", "exe", "cmdline", "username"]):
            try:
                pinfo = proc.info
                if pinfo.get("username") != username:
                    continue

                pname = (pinfo.get("name") or "").strip()
                pname_low = pname.lower()
                if pname_low in PROTECTED_PROCESSES or pname in PROTECTED_PROCESSES:
                    continue

                exe_base = os.path.basename(pinfo.get("exe") or "").strip().lower()
                cmdline = pinfo.get("cmdline") or []
                cmd_basenames = {
                    os.path.basename(arg).strip().lower()
                    for arg in cmdline[:3]
                    if arg and not arg.startswith("-")
                }

                matched_app = None
                for blocked in blocked_set:
                    if (
                        pname_low == blocked
                        or exe_base == blocked
                        or blocked in cmd_basenames
                        or (len(blocked) >= 4 and (pname_low.startswith(blocked) or exe_base.startswith(blocked)))
                    ):
                        matched_app = blocked
                        break

                if matched_app:
                    pid = pinfo["pid"]
                    try:
                        proc.terminate()
                        try:
                            proc.wait(timeout=0.3)
                        except psutil.TimeoutExpired:
                            proc.kill()
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass

                    # Deduplicate log within 10 seconds for multi-process apps (no desktop notification for blocked apps)
                    dedup_key = (username, matched_app)
                    last_logged = self._recent_kill_Timestamps.get(dedup_key, 0)
                    if now - last_logged > 10.0:
                        self._recent_kill_Timestamps[dedup_key] = now
                        msg = f"Zablokowano niedozwoloną aplikację '{pname or matched_app}' (PID {pid})."
                        self.add_log(msg, "BLOCK", username=username)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

    def get_user_processes(self, username: str) -> list:
        """
        Returns a list of active user processes (grouped/filtered for readability in the parent GUI).
        """
        procs = []
        for proc in psutil.process_iter(["pid", "name", "exe", "cmdline", "username", "cpu_percent", "memory_info", "create_time"]):
            try:
                pinfo = proc.info
                if pinfo.get("username") != username:
                    continue
                pname = (pinfo.get("name") or "").strip()
                if not pname or pname.lower() in PROTECTED_PROCESSES or pname in PROTECTED_PROCESSES:
                    continue
                if pname.startswith(("kworker", "systemd", "dbus", "gvfs", "xdg-", "at-spi", "pipewire")):
                    continue

                mem_mb = 0.0
                if pinfo.get("memory_info"):
                    mem_mb = round(pinfo["memory_info"].rss / (1024 * 1024), 1)

                exe_path = pinfo.get("exe") or ""
                procs.append({
                    "pid": pinfo["pid"],
                    "name": pname,
                    "exe": exe_path,
                    "mem_mb": mem_mb,
                    "started": datetime.fromtimestamp(pinfo["create_time"]).strftime("%H:%M:%S") if pinfo.get("create_time") else "",
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        procs.sort(key=lambda x: (-x["mem_mb"], x["name"].lower()))
        return procs

    # ------------------------------------------------------------------
    # Per-User Internet Data Accounting (Download + Upload) & Blocking
    # ------------------------------------------------------------------
    @staticmethod
    def _read_system_net_bytes() -> int:
        """
        Reads total network bytes (bytes_recv + bytes_sent) across all non-loopback
        network interfaces directly from kernel `/proc/net/dev` via `psutil`.
        """
        total = 0
        try:
            for nic, st in psutil.net_io_counters(pernic=True).items():
                if nic == "lo" or nic.startswith("lo"):
                    continue
                total += int(st.bytes_recv) + int(st.bytes_sent)
        except Exception:
            pass
        return total

    def _ensure_uid_accounting_rules(self, uid: int):
        """
        Ensures iptables/ip6tables accounting rules exist for `uid`.
        """
        if os.geteuid() != 0:
            return
        tx_comment = f"OPIEKUN_TX_{uid}"
        for ipt in ("/usr/sbin/iptables", "/usr/sbin/ip6tables"):
            if not os.path.exists(ipt):
                continue
            try:
                chk_tx = subprocess.run(
                    [ipt, "-C", "OUTPUT", "-m", "owner", "--uid-owner", str(uid), "!", "-o", "lo",
                     "-m", "comment", "--comment", tx_comment],
                    capture_output=True, timeout=2
                )
                if chk_tx.returncode != 0:
                    subprocess.run(
                        [ipt, "-I", "OUTPUT", "1", "-m", "owner", "--uid-owner", str(uid), "!", "-o", "lo",
                         "-m", "comment", "--comment", tx_comment],
                        capture_output=True, timeout=2
                    )
            except Exception:
                pass

    def _read_uid_iptables_bytes(self, uid: int) -> int:
        """Reads sent bytes from iptables and ip6tables rules for `uid`."""
        if os.geteuid() != 0:
            return 0
        self._ensure_uid_accounting_rules(uid)
        tx_comment = f"OPIEKUN_TX_{uid}"
        total = 0
        for ipt in ("/usr/sbin/iptables", "/usr/sbin/ip6tables"):
            if not os.path.exists(ipt):
                continue
            try:
                res = subprocess.run(
                    [ipt, "-L", "OUTPUT", "-v", "-n", "-x"],
                    capture_output=True, text=True, timeout=2
                )
                if res.returncode == 0:
                    for line in res.stdout.splitlines():
                        if tx_comment in line:
                            parts = line.split()
                            if len(parts) >= 2 and parts[1].isdigit():
                                total += int(parts[1])
            except Exception:
                pass
        return total

    @staticmethod
    def _get_nft_bin():
        return "/usr/sbin/nft" if os.path.exists("/usr/sbin/nft") else shutil.which("nft")

    def _sync_user_data_quota(self, uid: int, limit_bytes: int, used_bytes: int, active: bool):
        """
        Enforces exact kernel-level byte quota for `uid` (both download & upload via ct mark)
        using nftables so downloads halt immediately at the configured MB limit without polling overshoot.
        """
        if os.geteuid() != 0 or uid < 1000:
            return
        nft_bin = self._get_nft_bin()
        if not nft_bin:
            return

        quota_name = f"user_quota_{uid}"
        out_chain = f"quota_out_{uid}"
        in_chain = f"quota_in_{uid}"

        if not active:
            for ch in (out_chain, in_chain):
                try:
                    subprocess.run([nft_bin, "flush", "chain", "inet", "polonos_opiekun", ch], capture_output=True, timeout=2)
                    subprocess.run([nft_bin, "delete", "chain", "inet", "polonos_opiekun", ch], capture_output=True, timeout=2)
                except Exception:
                    pass
            try:
                subprocess.run([nft_bin, "delete", "quota", "inet", "polonos_opiekun", quota_name], capture_output=True, timeout=2)
            except Exception:
                pass
            self._quota_base_used.pop(uid, None)
            self._quota_limit_bytes.pop(uid, None)
            return

        # Skip recreation if already configured for this exact limit
        if uid in self._quota_limit_bytes and self._quota_limit_bytes[uid] == limit_bytes:
            return

        rem_bytes = max(1, int(limit_bytes) - int(used_bytes))
        try:
            subprocess.run([nft_bin, "add", "table", "inet", "polonos_opiekun"], capture_output=True, timeout=2)
            for ch in (out_chain, in_chain):
                subprocess.run([nft_bin, "flush", "chain", "inet", "polonos_opiekun", ch], capture_output=True, timeout=2)
                subprocess.run([nft_bin, "delete", "chain", "inet", "polonos_opiekun", ch], capture_output=True, timeout=2)
            subprocess.run([nft_bin, "delete", "quota", "inet", "polonos_opiekun", quota_name], capture_output=True, timeout=2)

            res_q = subprocess.run(
                [nft_bin, "add", "quota", "inet", "polonos_opiekun", quota_name,
                 "{", "over", str(rem_bytes), "bytes", "}"],
                capture_output=True, timeout=2
            )
            if res_q.returncode != 0:
                return

            subprocess.run(
                [nft_bin, "add", "chain", "inet", "polonos_opiekun", out_chain,
                 "{ type filter hook output priority -150; policy accept; }"],
                capture_output=True, timeout=2
            )
            subprocess.run(
                [nft_bin, "add", "chain", "inet", "polonos_opiekun", in_chain,
                 "{ type filter hook input priority -150; policy accept; }"],
                capture_output=True, timeout=2
            )
            subprocess.run(
                [nft_bin, "add", "rule", "inet", "polonos_opiekun", out_chain,
                 "meta", "skuid", str(uid), "oifname", "!=", "lo", "ct", "mark", "set", str(uid)],
                capture_output=True, timeout=2
            )
            subprocess.run(
                [nft_bin, "add", "rule", "inet", "polonos_opiekun", out_chain,
                 "ct", "mark", str(uid), "quota", "name", quota_name, "drop"],
                capture_output=True, timeout=2
            )
            subprocess.run(
                [nft_bin, "add", "rule", "inet", "polonos_opiekun", in_chain,
                 "ct", "mark", str(uid), "quota", "name", quota_name, "drop"],
                capture_output=True, timeout=2
            )

            self._quota_base_used[uid] = int(used_bytes)
            self._quota_limit_bytes[uid] = int(limit_bytes)
        except Exception:
            pass

    def _read_user_quota_used(self, uid: int):
        """
        Reads exact kernel-counted bytes from nftables quota for `uid`, or returns None if unavailable.
        """
        if os.geteuid() != 0 or uid not in self._quota_base_used:
            return None
        nft_bin = self._get_nft_bin()
        if not nft_bin:
            return None
        try:
            res = subprocess.run(
                [nft_bin, "-j", "list", "quota", "inet", "polonos_opiekun", f"user_quota_{uid}"],
                capture_output=True, text=True, timeout=2
            )
            if res.returncode == 0 and res.stdout:
                data = json.loads(res.stdout)
                for item in data.get("nftables", []):
                    q = item.get("quota")
                    if isinstance(q, dict) and "used" in q:
                        return self._quota_base_used[uid] + int(q["used"])
        except Exception:
            pass
        return None

    def set_user_internet_blocked(self, uid: int, should_block: bool):
        """
        Blocks or unblocks all non-loopback network traffic (and DNS port 53) for `uid`
        using both `nftables` (`/usr/sbin/nft`) and `iptables`/`ip6tables` (`OUTPUT` chain),
        immediately halting any ongoing downloads or new connections when the daily MB limit is exceeded.
        """
        if os.geteuid() != 0 or uid < 1000:
            return

        # 1. Enforce via nftables (native Debian 12/13 / PolonOS firewall engine)
        nft_bin = "/usr/sbin/nft" if os.path.exists("/usr/sbin/nft") else shutil.which("nft")
        if nft_bin:
            chain_name = f"user_block_{uid}"
            try:
                if should_block:
                    subprocess.run([nft_bin, "add", "table", "inet", "polonos_opiekun"], capture_output=True, timeout=2)
                    subprocess.run(
                        [nft_bin, "add", "chain", "inet", "polonos_opiekun", chain_name,
                         "{ type filter hook output priority -100; policy accept; }"],
                        capture_output=True, timeout=2
                    )
                    subprocess.run([nft_bin, "flush", "chain", "inet", "polonos_opiekun", chain_name], capture_output=True, timeout=2)
                    subprocess.run(
                        [nft_bin, "add", "rule", "inet", "polonos_opiekun", chain_name,
                         "meta", "skuid", str(uid), "oifname", "!=", "lo", "reject"],
                        capture_output=True, timeout=2
                    )
                    subprocess.run(
                        [nft_bin, "add", "rule", "inet", "polonos_opiekun", chain_name,
                         "meta", "skuid", str(uid), "udp", "dport", "53", "reject"],
                        capture_output=True, timeout=2
                    )
                    subprocess.run(
                        [nft_bin, "add", "rule", "inet", "polonos_opiekun", chain_name,
                         "meta", "skuid", str(uid), "tcp", "dport", "53", "reject"],
                        capture_output=True, timeout=2
                    )
                else:
                    subprocess.run([nft_bin, "flush", "chain", "inet", "polonos_opiekun", chain_name], capture_output=True, timeout=2)
                    subprocess.run([nft_bin, "delete", "chain", "inet", "polonos_opiekun", chain_name], capture_output=True, timeout=2)
            except Exception:
                pass

        # 2. Enforce via iptables & ip6tables (both nft and legacy backends if present)
        blk_comment = f"OPIEKUN_BLOCK_{uid}"
        dnsu_comment = f"OPIEKUN_DNSU_{uid}"
        dnst_comment = f"OPIEKUN_DNST_{uid}"
        ipt_bins = [
            "/usr/sbin/iptables", "/usr/sbin/ip6tables",
            "/usr/sbin/iptables-legacy", "/usr/sbin/ip6tables-legacy",
        ]
        for ipt in ipt_bins:
            if not os.path.exists(ipt):
                continue
            for rule_args in (
                ["OUTPUT", "-m", "owner", "--uid-owner", str(uid), "!", "-o", "lo", "-m", "comment", "--comment", blk_comment, "-j", "REJECT"],
                ["OUTPUT", "-m", "owner", "--uid-owner", str(uid), "-p", "udp", "--dport", "53", "-m", "comment", "--comment", dnsu_comment, "-j", "REJECT"],
                ["OUTPUT", "-m", "owner", "--uid-owner", str(uid), "-p", "tcp", "--dport", "53", "-m", "comment", "--comment", dnst_comment, "-j", "REJECT"],
            ):
                try:
                    chk = subprocess.run([ipt, "-C"] + rule_args, capture_output=True, timeout=2)
                    exists = (chk.returncode == 0)
                    if should_block and not exists:
                        subprocess.run([ipt, "-I", "OUTPUT", "1"] + rule_args, capture_output=True, timeout=2)
                    elif not should_block and exists:
                        while subprocess.run([ipt, "-D"] + rule_args, capture_output=True, timeout=2).returncode == 0:
                            pass
                except Exception:
                    pass

    # ------------------------------------------------------------------
    # Periodic Daemon Monitoring Step
    # ------------------------------------------------------------------
    def step(self):
        """
        Single monitoring iteration executed every 2 seconds by the daemon.
        """
        now = time.time()
        elapsed = max(0.0, min(10.0, now - self._last_tick_time))
        self._last_tick_time = now

        # Reload config if modified on disk
        self.config = self.load_config()
        online_users = self.get_logged_in_users()
        child_users = self.get_system_human_users()
        try:
            self.activity_tracker.update_from_daemon_step(child_users, online_users, elapsed)
        except Exception as e:
            print(f"[PolonOS Opiekun] Błąd aktualizacji historii aktywności: {e}")

        try:
            self.web_blocker.update_from_step(online_users)
        except Exception as e:
            print(f"[PolonOS Opiekun] Błąd aktualizacji blokady stron WWW: {e}")

        state_dirty = False

        # Read hardware network interface delta (Download + Upload bytes across all non-lo interfaces)
        cur_sys_net = self._read_system_net_bytes()
        sys_net_delta = max(0, cur_sys_net - self._last_system_net_bytes) if self._last_system_net_bytes > 0 else 0
        self._last_system_net_bytes = cur_sys_net

        child_uid_map = {u["username"]: int(u["uid"]) for u in child_users}

        # Track when each user session became active so we don't kill Xsession at t=0.2s mid-init
        for u_on in list(self._user_online_since.keys()):
            if u_on not in online_users:
                del self._user_online_since[u_on]
        for u_on in online_users:
            if u_on not in self._user_online_since:
                self._user_online_since[u_on] = now

        for username, raw_cfg in list(self.config.get("users", {}).items()):
            if self.is_admin_user(username):
                continue
            u_cfg = self.get_user_config(username)
            uid = child_uid_map.get(username, -1)
            u_state = self.get_user_state(username)

            if not u_cfg.get("enabled", False):
                if u_state.get("data_blocked", False) and uid >= 1000:
                    self.set_user_internet_blocked(uid, False)
                    u_state["data_blocked"] = False
                    state_dirty = True
                if self.is_lock_screen_running(username):
                    self.stop_lock_screen(username)
                continue

            is_online = username in online_users

            # Update per-user internet data transfer (Download + Upload bytes) and enforce MB limit
            if uid >= 1000:
                data_lim_on = bool(u_cfg.get("data_limit_enabled", False))
                limit_mb = max(1, int(u_cfg.get("daily_data_limit_mb", 1024)))
                limit_bytes = limit_mb * 1024 * 1024
                used_b = int(u_state.get("used_data_bytes", 0))

                if data_lim_on and is_online and not u_state.get("data_blocked", False) and used_b < limit_bytes:
                    self._sync_user_data_quota(uid, limit_bytes, used_b, True)
                elif not data_lim_on or not is_online:
                    self._sync_user_data_quota(uid, 0, 0, False)

                if is_online and not u_state.get("data_blocked", False):
                    nft_used = self._read_user_quota_used(uid) if data_lim_on else None
                    if nft_used is not None:
                        if nft_used > used_b:
                            u_state["used_data_bytes"] = nft_used
                            used_b = nft_used
                            state_dirty = True
                    elif sys_net_delta > 0:
                        u_state["used_data_bytes"] = used_b + sys_net_delta
                        used_b = u_state["used_data_bytes"]
                        state_dirty = True

                if data_lim_on:
                    data_warns = u_state.setdefault("data_warnings_sent", [])
                    if is_online and u_cfg.get("notify_warnings", True):
                        if used_b >= int(limit_bytes * 0.85) and "85pct" not in data_warns and used_b < limit_bytes:
                            data_warns.append("85pct")
                            rem_mb = max(1, int((limit_bytes - used_b) / (1024 * 1024)))
                            self.send_user_notification(
                                username,
                                "PolonOS Opiekun – Kończy się limit internetu",
                                f"Pozostało ok. {rem_mb} MB z dzisiejszego limitu danych ({limit_mb} MB).",
                                urgency="normal",
                            )
                            state_dirty = True
                    if used_b >= limit_bytes:
                        if not u_state.get("data_blocked", False):
                            self.set_user_internet_blocked(uid, True)
                            u_state["data_blocked"] = True
                            state_dirty = True
                            self.add_log(
                                f"Przekroczono dzienny limit danych internetowych ({limit_mb} MB) – zablokowano dostęp do internetu dla '{username}'.",
                                "BLOCK",
                                username=username,
                            )
                            if is_online:
                                self.send_user_notification(
                                    username,
                                    "PolonOS Opiekun – Limit internetu wyczerpany",
                                    f"Wykorzystano dzienny limit danych ({limit_mb} MB). Dostęp do internetu został zablokowany na dziś.",
                                    urgency="critical",
                                )
                    else:
                        if u_state.get("data_blocked", False):
                            self.set_user_internet_blocked(uid, False)
                            u_state["data_blocked"] = False
                            state_dirty = True
                else:
                    if u_state.get("data_blocked", False):
                        self.set_user_internet_blocked(uid, False)
                        u_state["data_blocked"] = False
                        state_dirty = True

            if not is_online:
                continue

            u_state["last_seen"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            state_dirty = True

            # 1. Check if account is explicitly locked by parent -> Fullscreen Lock Screen (no SDDM kill)
            if u_cfg.get("account_locked", False):
                self.enforce_screen_lockdown(
                    username,
                    uid,
                    "account_locked",
                    f"Konto użytkownika '{username}' jest zablokowane przez rodzica – aktywowano pełnoekranową blokadę ekranu."
                )
                continue

            # 2. Check allowed hours schedule (bedtime / time window) -> Fullscreen Lock Screen
            if u_cfg.get("allowed_hours_enabled", False):
                start_h = u_cfg.get("allowed_start", "08:00")
                end_h = u_cfg.get("allowed_end", "20:00")
                if not self.is_within_allowed_hours(start_h, end_h):
                    self.enforce_screen_lockdown(
                        username,
                        uid,
                        "allowed_hours",
                        f"Poza dozwolonymi godzinami ({start_h}–{end_h}) – aktywowano pełnoekranową blokadę ekranu dla '{username}'."
                    )
                    continue

            # 3. Check & update daily active time limit -> Fullscreen Lock Screen when exhausted
            if u_cfg.get("time_limit_enabled", True):
                eff_limit_min = self.get_effective_limit_minutes(u_cfg, u_state)
                limit_sec = eff_limit_min * 60.0
                if float(u_state.get("used_seconds", 0.0)) < limit_sec:
                    u_state["used_seconds"] = float(u_state.get("used_seconds", 0.0)) + elapsed
                rem_sec = limit_sec - u_state["used_seconds"]

                warnings_sent = u_state.setdefault("warnings_sent", [])
                if u_cfg.get("notify_warnings", True):
                    if 0 < rem_sec <= 15 * 60 and "15m" not in warnings_sent and eff_limit_min > 15:
                        warnings_sent.append("15m")
                        self.send_user_notification(
                            username,
                            "PolonOS Opiekun – Pozostało 15 minut",
                            "Pozostało 15 minut dzisiejszego limitu czasu przy komputerze.",
                            urgency="normal",
                        )
                    if 0 < rem_sec <= 5 * 60 and "5m" not in warnings_sent and eff_limit_min > 5:
                        warnings_sent.append("5m")
                        self.send_user_notification(
                            username,
                            "PolonOS Opiekun – Pozostało 5 minut!",
                            "Twój czas dobiega końca. Zapisz otwarte pliki – za 5 minut ekran zostanie zablokowany.",
                            urgency="normal",
                        )
                    if 0 < rem_sec <= 60 and "1m" not in warnings_sent:
                        warnings_sent.append("1m")
                        self.send_user_notification(
                            username,
                            "PolonOS Opiekun – Ostatnia minuta!",
                            "Za 60 sekund nastąpi blokada ekranu konta dziecka.",
                            urgency="critical",
                        )

                if rem_sec <= 0:
                    self.save_state()
                    self.enforce_screen_lockdown(
                        username,
                        uid,
                        "time_limit",
                        f"Wyczerpano dzienny limit czasu ({eff_limit_min} min) – zablokowano ekran użytkownika '{username}'."
                    )
                    continue

            # If we reached here, the child's screen is NOT locked; ensure lock screen is closed
            if self.is_lock_screen_running(username):
                self.stop_lock_screen(username)

            # 4. Enforce process blacklist
            self.enforce_process_blacklist(username, u_cfg.get("blocked_apps", []))

            # 5. Enforce website & keyword block on newly visited pages
            if u_cfg.get("web_block_enabled", True) and (u_cfg.get("blocked_sites") or u_cfg.get("blocked_keywords")):
                try:
                    today_act = self.activity_tracker.get_user_day_activity(username)
                    for w_item in today_act.get("web", [])[:15]:
                        wid = w_item.get("id", "")
                        if not wid or wid in self._seen_blocked_web_ids:
                            continue
                        w_url = w_item.get("url", "")
                        w_title = w_item.get("title", "")
                        blocked_match, reason_type, matched_pat = self.web_blocker.match_url_or_title(username, w_url, w_title)
                        if blocked_match:
                            self._seen_blocked_web_ids.add(wid)
                            reason_lbl = "zablokowany adres" if reason_type == "site" else "zablokowane słowo kluczowe"
                            self.add_log(
                                f"Zablokowano stronę '{w_item.get('domain', w_url)}' ({reason_lbl}: '{matched_pat}').",
                                "BLOCK",
                                username=username,
                            )
                except Exception:
                    pass

        if state_dirty:
            self.save_state()

    # ------------------------------------------------------------------
    # Administrative Mutators
    # ------------------------------------------------------------------
    def set_user_config(self, username: str, new_cfg: dict) -> dict:
        if self.is_admin_user(username):
            raise ValueError("Konto administratora (rodzica / root) nie podlega ograniczeniom kontroli rodzicielskiej.")
        self.config = self.load_config()
        merged = dict(DEFAULT_USER_CONFIG)
        merged.update(self.config.get("users", {}).get(username, {}))
        merged.update(new_cfg)
        merged["blocked_apps"] = sorted(
            list({str(x).strip().lower() for x in merged.get("blocked_apps", []) if str(x).strip()})
        )
        merged["blocked_sites"] = sorted(
            list({str(x).strip().lower() for x in merged.get("blocked_sites", []) if str(x).strip()})
        )
        merged["blocked_keywords"] = [
            str(x).strip() for x in merged.get("blocked_keywords", []) if str(x).strip()
        ]
        merged["blocked_redirect_url"] = str(merged.get("blocked_redirect_url", "") or "").strip()
        self.config.setdefault("users", {})[username] = merged
        self.save_config()

        try:
            self.web_blocker.update_from_step(self.get_active_users())
            self.web_blocker._heal_youtube_service_workers()
        except Exception:
            pass

        status_txt = "WŁĄCZONA" if merged.get("enabled") else "WYŁĄCZONA"
        # Immediately update internet block state if data limit was toggled or increased
        try:
            pw = pwd.getpwnam(username)
            u_state = self.get_user_state(username)
            used_b = int(u_state.get("used_data_bytes", 0))
            lim_b = max(1, int(merged.get("daily_data_limit_mb", 1024))) * 1024 * 1024
            should_blk = bool(merged.get("enabled", False)) and bool(merged.get("data_limit_enabled", False)) and (used_b >= lim_b)
            self.set_user_internet_blocked(pw.pw_uid, should_blk)
            self._quota_limit_bytes.pop(pw.pw_uid, None)
            if bool(merged.get("enabled", False)) and bool(merged.get("data_limit_enabled", False)) and not should_blk:
                self._sync_user_data_quota(pw.pw_uid, lim_b, used_b, True)
            else:
                self._sync_user_data_quota(pw.pw_uid, 0, 0, False)
            u_state["data_blocked"] = should_blk
            self.save_state()
        except Exception:
            pass

        if not merged.get("enabled") or not merged.get("account_locked"):
            self.stop_lock_screen(username)

        self.add_log(
            f"Zaktualizowano ustawienia dla konta '{username}' (Ochrona: {status_txt}, Limit czasu: {merged.get('daily_limit_minutes')} min, Limit danych: {merged.get('daily_data_limit_mb')} MB, Zablokowane aplikacje: {len(merged['blocked_apps'])}).",
            "ADMIN",
            username=username,
        )
        return merged

    def add_bonus_time(self, username: str, minutes: int) -> dict:
        self.state = self.load_state()
        u_state = self.get_user_state(username)
        u_state["bonus_minutes"] = int(u_state.get("bonus_minutes", 0)) + int(minutes)
        # Clear warning flags so child gets fresh warnings if time was extended
        u_state["warnings_sent"] = []
        self.save_state()
        if minutes > 0:
            self.stop_lock_screen(username)
        sign = f"+{minutes}" if minutes >= 0 else str(minutes)
        self.add_log(
            f"Zmieniono dzisiejszy czas dla '{username}' o {sign} min (łącznie bonus: {u_state['bonus_minutes']} min).",
            "ADMIN",
            username=username,
        )
        return u_state

    def reset_today_usage(self, username: str) -> dict:
        self.state = self.load_state()
        u_state = self.get_user_state(username)
        u_state["used_seconds"] = 0.0
        u_state["bonus_minutes"] = 0
        u_state["warnings_sent"] = []
        u_state["used_data_bytes"] = 0
        u_state["data_warnings_sent"] = []
        u_state["data_blocked"] = False
        try:
            pw = pwd.getpwnam(username)
            self.set_user_internet_blocked(pw.pw_uid, False)
            self._sync_user_data_quota(pw.pw_uid, 0, 0, False)
            self._last_iptables_counters[pw.pw_uid] = self._read_uid_iptables_bytes(pw.pw_uid)
        except Exception:
            pass
        self.save_state()
        self.stop_lock_screen(username)
        self.add_log(f"Zresetowano dzisiejszy licznik czasu i danych dla użytkownika '{username}'.", "ADMIN", username=username)
        return u_state

    def kill_user_process(self, username: str, pid: int, add_to_blacklist: bool = False) -> str:
        proc_name = ""
        try:
            p = psutil.Process(int(pid))
            if p.username() != username:
                raise ValueError(f"Proces PID {pid} nie należy do użytkownika {username}.")
            proc_name = p.name()
            p.terminate()
            try:
                p.wait(timeout=0.5)
            except psutil.TimeoutExpired:
                p.kill()
        except psutil.NoSuchProcess:
            pass

        if add_to_blacklist and proc_name:
            u_cfg = self.get_user_config(username)
            apps = set(u_cfg.get("blocked_apps", []))
            apps.add(proc_name.lower())
            u_cfg["blocked_apps"] = sorted(list(apps))
            self.set_user_config(username, u_cfg)

        self.add_log(
            f"Ręcznie zakończono proces '{proc_name or pid}' (PID {pid}) użytkownika '{username}'"
            + (" i dodano do czarnej listy." if add_to_blacklist else "."),
            "ADMIN",
            username=username,
        )
        return proc_name or str(pid)

    def clear_logs(self):
        self.state = self.load_state()
        self.state["logs"] = []
        self.save_state()

    def create_child_user(self, username: str, fullname: str, password: str) -> dict:
        """
        Creates a new standard Linux account for a child and initializes PolonOS Opiekun protection.
        """
        username = username.strip().lower()
        if not username or not username.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Nazwa użytkownika może zawierać tylko małe litery, cyfry, myślnik i podkreślenie.")

        try:
            pwd.getpwnam(username)
            raise ValueError(f"Konto o nazwie '{username}' już istnieje w systemie.")
        except KeyError:
            pass

        cmd = ["useradd", "-m", "-s", "/bin/bash"]
        if fullname.strip():
            cmd.extend(["-c", fullname.strip()])
        cmd.append(username)

        res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if res.returncode != 0:
            raise RuntimeError(f"Błąd tworzenia konta (useradd): {res.stderr.strip()}")

        # Set password via chpasswd
        chp = subprocess.run(
            ["chpasswd"],
            input=f"{username}:{password}\n",
            capture_output=True,
            text=True,
            timeout=10,
        )
        if chp.returncode != 0:
            raise RuntimeError(f"Błąd ustawiania hasła (chpasswd): {chp.stderr.strip()}")

        # Enable parental control by default for newly created child account
        cfg = dict(DEFAULT_USER_CONFIG)
        cfg["enabled"] = True
        self.set_user_config(username, cfg)
        self.add_log(f"Utworzono nowe konto dziecka '{username}' ({fullname}) i włączono ochronę.", "ADMIN", username=username)
        return cfg

    def verify_admin_password(self, password: str) -> bool:
        """
        Verifies if `password` matches the system password of `root` or any administrator
        user in `sudo`/`wheel`/`admin` groups by checking `/etc/shadow` via `libcrypt`.
        """
        if not password or os.geteuid() != 0:
            return False
        try:
            import ctypes
            import ctypes.util
            import hmac
            libcrypt = ctypes.CDLL(ctypes.util.find_library("crypt") or "libcrypt.so.1")
            libcrypt.crypt.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
            libcrypt.crypt.restype = ctypes.c_char_p

            admin_set = self.get_admin_users()
            pw_bytes = password.encode("utf-8")
            with open("/etc/shadow", "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    parts = line.strip().split(":")
                    if len(parts) < 2:
                        continue
                    uname, enc_hash = parts[0], parts[1]
                    if uname not in admin_set:
                        continue
                    if not enc_hash or enc_hash.startswith(("!", "*")):
                        continue
                    res = libcrypt.crypt(pw_bytes, enc_hash.encode("utf-8"))
                    if res and hmac.compare_digest(res.decode("utf-8", errors="ignore"), enc_hash):
                        return True
        except Exception as e:
            print(f"[PolonOS Opiekun] Błąd weryfikacji hasła administratora: {e}")
        return False

    def parent_quick_unlock(self, username: str, password: str, action: str, minutes: int = 30) -> dict:
        """
        Authenticates parent password from the fullscreen lock screen and grants bonus time
        or unlocks the child's account for today.
        """
        if not self.verify_admin_password(password):
            raise ValueError("Nieprawidłowe hasło administratora systemu.")

        self.config = self.load_config()
        self.state = self.load_state()
        u_cfg = self.get_user_config(username)
        u_state = self.get_user_state(username)

        if u_cfg.get("account_locked", False):
            u_cfg["account_locked"] = False
            self.config.setdefault("users", {})[username] = u_cfg
            self.save_config()

        if u_cfg.get("allowed_hours_enabled", False):
            sh = u_cfg.get("allowed_start", "08:00")
            eh = u_cfg.get("allowed_end", "20:00")
            if not self.is_within_allowed_hours(sh, eh):
                u_cfg["allowed_hours_enabled"] = False
                self.config.setdefault("users", {})[username] = u_cfg
                self.save_config()

        if action == "unlock_today":
            u_state["used_seconds"] = 0.0
            u_state["bonus_minutes"] = max(int(u_state.get("bonus_minutes", 0)), 60)
            u_state["warnings_sent"] = []
            self.save_state()
            self.add_log(f"Rodzic odblokował ekran konta '{username}' na dzisiaj.", "ADMIN", username=username)
        else:
            add_m = max(5, int(minutes))
            eff_min = self.get_effective_limit_minutes(u_cfg, u_state)
            used_min = int(float(u_state.get("used_seconds", 0.0)) // 60)
            # Ensure new effective limit is at least used_min + add_m
            needed_bonus = max(int(u_state.get("bonus_minutes", 0)) + add_m, (used_min - eff_min) + int(u_state.get("bonus_minutes", 0)) + add_m)
            u_state["bonus_minutes"] = needed_bonus
            u_state["warnings_sent"] = []
            self.save_state()
            self.add_log(f"Rodzic przyznał +{add_m} min z ekranu blokady dla '{username}'.", "ADMIN", username=username)

        self.stop_lock_screen(username)
        return u_state

    def get_user_self_status(self, username: str) -> dict:
        """
        Returns strictly scoped, non-sensitive time-limit summary ONLY for `username`.
        Used by the unauthenticated 'Widok Dziecka' (Child View) so the child can see
        their own remaining screen time without any access to other users, blacklists, or logs.
        """
        self.config = self.load_config()
        self.state = self.load_state()

        fullname = username
        try:
            p = pwd.getpwnam(username)
            fullname = p.pw_gecos.split(",")[0].strip() if p.pw_gecos else username
            if not fullname:
                fullname = username
        except KeyError:
            pass

        is_admin = self.is_admin_user(username)
        u_cfg = self.get_user_config(username)
        u_state = self.get_user_state(username)
        eff_limit_min = self.get_effective_limit_minutes(u_cfg, u_state)
        used_sec = float(u_state.get("used_seconds", 0.0))
        enabled = bool(u_cfg.get("enabled", False)) and not is_admin
        account_locked = bool(u_cfg.get("account_locked", False)) and not is_admin
        time_limit_on = bool(u_cfg.get("time_limit_enabled", True)) and not is_admin
        rem_sec = max(0.0, (eff_limit_min * 60.0) - used_sec) if time_limit_on else -1.0
        allowed_hours_on = bool(u_cfg.get("allowed_hours_enabled", False)) and not is_admin
        sh = str(u_cfg.get("allowed_start", "08:00"))
        eh = str(u_cfg.get("allowed_end", "20:00"))
        outside_hours = allowed_hours_on and not self.is_within_allowed_hours(sh, eh)

        screen_blocked = False
        block_reason_code = ""
        if enabled:
            if account_locked:
                screen_blocked = True
                block_reason_code = "account_locked"
            elif outside_hours:
                screen_blocked = True
                block_reason_code = "allowed_hours"
            elif time_limit_on and rem_sec <= 0:
                screen_blocked = True
                block_reason_code = "time_limit"

        return {
            "date": self.state.get("date", datetime.now().strftime("%Y-%m-%d")),
            "username": username,
            "fullname": fullname,
            "is_admin": is_admin,
            "enabled": enabled,
            "account_locked": account_locked,
            "time_limit_enabled": time_limit_on,
            "used_seconds": int(used_sec) if not is_admin else 0,
            "effective_limit_minutes": eff_limit_min,
            "remaining_seconds": int(rem_sec) if rem_sec >= 0 else -1,
            "bonus_minutes": int(u_state.get("bonus_minutes", 0)),
            "allowed_hours_enabled": allowed_hours_on,
            "allowed_start": sh,
            "allowed_end": eh,
            "outside_allowed_hours": outside_hours,
            "screen_blocked": screen_blocked,
            "block_reason_code": block_reason_code,
            "data_limit_enabled": bool(u_cfg.get("data_limit_enabled", False)) and not is_admin,
            "daily_data_limit_mb": int(u_cfg.get("daily_data_limit_mb", 1024)),
            "used_data_mb": round(float(u_state.get("used_data_bytes", 0)) / (1024.0 * 1024.0), 1) if not is_admin else 0.0,
            "data_blocked": bool(u_state.get("data_blocked", False)) and not is_admin,
        }

    def get_full_snapshot(self) -> dict:
        self.config = self.load_config()
        self.state = self.load_state()
        return {
            "date": self.state.get("date", datetime.now().strftime("%Y-%m-%d")),
            "users": self.get_system_human_users(),
            "logs": self.state.get("logs", [])[:100],
        }

    def get_user_day_activity(self, username: str, day_str: str = "") -> dict:
        return self.activity_tracker.get_user_day_activity(username, day_str)

    def delete_user_activity(
        self,
        username: str,
        day_str: str,
        target: str,
        item_ids: list | None = None,
    ) -> bool:
        return self.activity_tracker.delete_activity_items(username, day_str, target, item_ids)

