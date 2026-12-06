#!/usr/bin/env python3
"""
PolonOS Opiekun - Systemd Root Daemon & D-Bus Service (org.polonos.Opiekun1).
Monitors child sessions, enforces daily screen-time limits (loginctl),
blocks blacklisted applications (psutil), and authenticates parent GUI requests via Polkit.
Strictly isolates other users' data so unprivileged accounts can only query their own time counter.
"""
import os
import pwd
import sys
import json
import time
import signal
import traceback

# Ensure parent src directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import dbus
import dbus.service
import dbus.mainloop.glib
from gi.repository import GLib

from daemon.core_manager import OpiekunCoreManager

DBUS_BUS_NAME = "org.polonos.Opiekun1"
DBUS_OBJECT_PATH = "/org/polonos/Opiekun1"
DBUS_INTERFACE = "org.polonos.Opiekun1"
POLKIT_ACTION_ID = "org.polonos.opiekun.manage"


class OpiekunDBusService(dbus.service.Object):
    """
    D-Bus System Bus Service for PolonOS Opiekun.
    """

    def __init__(self, bus: dbus.Bus, core: OpiekunCoreManager):
        self.bus = bus
        self.core = core
        self._authorized_senders = {}  # sender_bus_name -> expiry_timestamp
        bus_name = dbus.service.BusName(DBUS_BUS_NAME, bus=bus)
        super().__init__(bus_name, DBUS_OBJECT_PATH)

    def _get_caller_uid(self, sender: str) -> int:
        if not sender:
            return -1
        try:
            dbus_iface = dbus.Interface(
                self.bus.get_object("org.freedesktop.DBus", "/org/freedesktop/DBus"),
                "org.freedesktop.DBus",
            )
            return int(dbus_iface.GetConnectionUnixUser(sender))
        except Exception:
            return -1

    def _check_polkit_auth(
        self,
        sender: str,
        action_id: str = POLKIT_ACTION_ID,
        allow_interaction: bool = True,
    ) -> bool:
        """
        Verifies via org.freedesktop.PolicyKit1.Authority whether the D-Bus caller
        is authorized for `action_id`. Caches verified D-Bus sender session.
        """
        if not sender:
            return False

        caller_uid = self._get_caller_uid(sender)
        if caller_uid == 0:
            return True

        now = time.time()
        expiry = self._authorized_senders.get(sender, 0.0)
        if expiry > now:
            # Extend active parent session while in use
            self._authorized_senders[sender] = now + 900.0
            return True

        try:
            proxy = self.bus.get_object(
                "org.freedesktop.PolicyKit1",
                "/org/freedesktop/PolicyKit1/Authority",
            )
            authority = dbus.Interface(proxy, "org.freedesktop.PolicyKit1.Authority")
            subject = (
                "system-bus-name",
                {"name": dbus.String(sender, variant_level=1)},
            )
            details = dbus.Dictionary({}, signature="ss")
            flags = dbus.UInt32(1 if allow_interaction else 0)
            cancellation_id = ""

            result = authority.CheckAuthorization(
                subject,
                action_id,
                details,
                flags,
                cancellation_id,
                timeout=120,
            )
            is_authorized = bool(result[0])
            if is_authorized:
                self._authorized_senders[sender] = time.time() + 900.0
            return is_authorized
        except Exception as e:
            print(f"[PolonOS Opiekun Daemon] Polkit CheckAuthorization error: {e}")
            return False

    def _require_auth(self, sender: str, allow_interaction: bool = True):
        if not self._check_polkit_auth(sender, allow_interaction=allow_interaction):
            raise dbus.DBusException(
                "Brak autoryzacji administratora (Polkit). Operacja została odrzucona.",
                name="org.polonos.Opiekun1.Error.NotAuthorized",
            )

    # ------------------------------------------------------------------
    # Unprivileged Child-Safe D-Bus Methods (Caller's Own Time Only)
    # ------------------------------------------------------------------
    @dbus.service.method(DBUS_INTERFACE, in_signature="", out_signature="s")
    def Ping(self) -> str:
        return "pong"

    @dbus.service.method(DBUS_INTERFACE, in_signature="", out_signature="s", sender_keyword="sender")
    def GetMyStatusJson(self, sender=None) -> str:
        """
        Safe method for 'Widok Dziecka': identifies caller via kernel-verified D-Bus UID
        and returns ONLY that user's own remaining screen time and schedule.
        """
        try:
            uid = self._get_caller_uid(sender)
            if uid < 0:
                raise RuntimeError("Nie można ustalić tożsamości użytkownika D-Bus.")
            pw = pwd.getpwuid(uid)
            status = self.core.get_user_self_status(pw.pw_name)
            status["daemon_running"] = True
            return json.dumps(status, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e), "daemon_running": True}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="ssi", out_signature="s", sender_keyword="sender")
    def ParentQuickUnlock(self, password: str, action: str, minutes: int, sender=None) -> str:
        """
        Allows the parent to unlock or add time directly on the child's fullscreen Lock Screen
        by verifying the system administrator password against /etc/shadow.
        """
        try:
            uid = self._get_caller_uid(sender)
            if uid < 0:
                return json.dumps({"ok": False, "error": "Nie można ustalić tożsamości konta."}, ensure_ascii=False)
            pw = pwd.getpwuid(uid)
            res = self.core.parent_quick_unlock(pw.pw_name, str(password), str(action), int(minutes))
            return json.dumps(res, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Polkit-Protected Parent Panel D-Bus Methods
    # ------------------------------------------------------------------
    @dbus.service.method(DBUS_INTERFACE, in_signature="", out_signature="b", sender_keyword="sender")
    def UnlockAdminSession(self, sender=None) -> bool:
        return self._check_polkit_auth(sender, allow_interaction=True)

    @dbus.service.method(DBUS_INTERFACE, in_signature="", out_signature="b", sender_keyword="sender")
    def LockAdminSession(self, sender=None) -> bool:
        if sender in self._authorized_senders:
            del self._authorized_senders[sender]
        return True

    @dbus.service.method(DBUS_INTERFACE, in_signature="", out_signature="s", sender_keyword="sender")
    def GetStateJson(self, sender=None) -> str:
        self._require_auth(sender, allow_interaction=False)
        try:
            snapshot = self.core.get_full_snapshot()
            snapshot["daemon_running"] = True
            return json.dumps(snapshot, ensure_ascii=False)
        except Exception as e:
            traceback.print_exc()
            return json.dumps({"error": str(e), "daemon_running": True}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="s", out_signature="s", sender_keyword="sender")
    def GetUserProcessesJson(self, username: str, sender=None) -> str:
        self._require_auth(sender, allow_interaction=False)
        try:
            procs = self.core.get_user_processes(str(username))
            return json.dumps({"processes": procs}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"error": str(e), "processes": []}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="ss", out_signature="s", sender_keyword="sender")
    def SetUserConfig(self, username: str, config_json: str, sender=None) -> str:
        self._require_auth(sender)
        try:
            new_cfg = json.loads(str(config_json))
            saved = self.core.set_user_config(str(username), new_cfg)
            self.core.step()
            return json.dumps({"ok": True, "config": saved}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="si", out_signature="s", sender_keyword="sender")
    def AddBonusTime(self, username: str, minutes: int, sender=None) -> str:
        self._require_auth(sender)
        try:
            st = self.core.add_bonus_time(str(username), int(minutes))
            return json.dumps({"ok": True, "state": st}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="s", out_signature="s", sender_keyword="sender")
    def ResetTodayUsage(self, username: str, sender=None) -> str:
        self._require_auth(sender)
        try:
            st = self.core.reset_today_usage(str(username))
            return json.dumps({"ok": True, "state": st}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="s", out_signature="s", sender_keyword="sender")
    def ForceLogoutUser(self, username: str, sender=None) -> str:
        self._require_auth(sender)
        try:
            uname = str(username)
            self.core.terminate_user_sessions(
                uname,
                f"Rodzic wymusił natychmiastowe wylogowanie użytkownika '{uname}' z panelu PolonOS Opiekun.",
            )
            return json.dumps({"ok": True}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="sib", out_signature="s", sender_keyword="sender")
    def KillUserProcess(self, username: str, pid: int, add_to_blacklist: bool, sender=None) -> str:
        self._require_auth(sender)
        try:
            pname = self.core.kill_user_process(str(username), int(pid), bool(add_to_blacklist))
            return json.dumps({"ok": True, "process": pname}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="", out_signature="s", sender_keyword="sender")
    def ClearLogs(self, sender=None) -> str:
        self._require_auth(sender)
        try:
            self.core.clear_logs()
            return json.dumps({"ok": True}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="sss", out_signature="s", sender_keyword="sender")
    def CreateChildUser(self, username: str, fullname: str, password: str, sender=None) -> str:
        self._require_auth(sender)
        try:
            cfg = self.core.create_child_user(str(username), str(fullname), str(password))
            return json.dumps({"ok": True, "config": cfg}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="ss", out_signature="s", sender_keyword="sender")
    def GetUserActivityJson(self, username: str, day_str: str, sender=None) -> str:
        self._require_auth(sender, allow_interaction=False)
        try:
            data = self.core.get_user_day_activity(str(username), str(day_str))
            data["ok"] = True
            return json.dumps(data, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e), "apps": [], "web": [], "available_days": []}, ensure_ascii=False)

    @dbus.service.method(DBUS_INTERFACE, in_signature="ssss", out_signature="s", sender_keyword="sender")
    def DeleteUserActivity(self, username: str, day_str: str, target: str, item_ids_json: str, sender=None) -> str:
        self._require_auth(sender)
        try:
            ids = json.loads(str(item_ids_json)) if item_ids_json else []
            self.core.delete_user_activity(str(username), str(day_str), str(target), ids)
            return json.dumps({"ok": True}, ensure_ascii=False)
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)


def main():
    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    core = OpiekunCoreManager()
    core.activity_tracker.start_network_sni_monitor()
    core.add_log("Uruchomiono usługę systemową PolonOS Opiekun Daemon.", "INFO")

    try:
        system_bus = dbus.SystemBus()
        _service = OpiekunDBusService(system_bus, core)
        print(f"[PolonOS Opiekun Daemon] Zarejestrowano usługę D-Bus: {DBUS_BUS_NAME}")
    except Exception as e:
        print(f"[PolonOS Opiekun Daemon] Ostrzeżenie: Nie udało się zarejestrować na magistrali SystemBus ({e}). Działanie w trybie samego monitora.")

    loop = GLib.MainLoop()

    def periodic_tick():
        try:
            core.step()
        except Exception as e:
            print(f"[PolonOS Opiekun Daemon] Błąd w pętli monitorującej: {e}")
        return True  # Continue timer

    # Run monitoring step every 4 seconds
    GLib.timeout_add_seconds(4, periodic_tick)

    def handle_sigterm(signum, frame):
        core.add_log("Zatrzymano usługę PolonOS Opiekun Daemon.", "INFO")
        loop.quit()

    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    loop.run()


if __name__ == "__main__":
    main()
