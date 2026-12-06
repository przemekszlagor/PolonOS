#!/usr/bin/env python3
"""
PolonOS Opiekun - Privileged Admin Helper (invoked via pkexec when needed).
Provides fallback privileged operations if D-Bus daemon is not yet running,
as well as ability to start/restart/enable the systemd service.
"""
import os
import sys
import json
import argparse
import subprocess

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from daemon.core_manager import OpiekunCoreManager


def main():
    parser = argparse.ArgumentParser(description="PolonOS Opiekun Privileged Helper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("auth-check")
    sub.add_parser("get-state")

    p_procs = sub.add_parser("get-processes")
    p_procs.add_argument("--user", required=True)

    p_set = sub.add_parser("set-config")
    p_set.add_argument("--user", required=True)
    p_set.add_argument("--json", required=True)

    p_bonus = sub.add_parser("add-bonus")
    p_bonus.add_argument("--user", required=True)
    p_bonus.add_argument("--minutes", type=int, required=True)

    p_reset = sub.add_parser("reset-usage")
    p_reset.add_argument("--user", required=True)

    p_logout = sub.add_parser("force-logout")
    p_logout.add_argument("--user", required=True)

    p_kill = sub.add_parser("kill-process")
    p_kill.add_argument("--user", required=True)
    p_kill.add_argument("--pid", type=int, required=True)
    p_kill.add_argument("--blacklist", action="store_true")

    sub.add_parser("clear-logs")

    p_create = sub.add_parser("create-user")
    p_create.add_argument("--user", required=True)
    p_create.add_argument("--fullname", default="")
    p_create.add_argument("--password", required=True)

    p_act = sub.add_parser("get-activity")
    p_act.add_argument("--user", required=True)
    p_act.add_argument("--day", default="")

    p_del_act = sub.add_parser("delete-activity")
    p_del_act.add_argument("--user", required=True)
    p_del_act.add_argument("--day", default="")
    p_del_act.add_argument("--target", required=True)
    p_del_act.add_argument("--ids-json", default="[]")

    sub.add_parser("start-daemon")

    args = parser.parse_args()
    core = OpiekunCoreManager()

    try:
        if args.cmd == "auth-check":
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "snapshot": snap}, ensure_ascii=False))
        elif args.cmd == "get-state":
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "snapshot": snap}, ensure_ascii=False))
        elif args.cmd == "get-processes":
            procs = core.get_user_processes(args.user)
            print(json.dumps({"ok": True, "processes": procs}, ensure_ascii=False))
        elif args.cmd == "set-config":
            cfg = json.loads(args.json)
            saved = core.set_user_config(args.user, cfg)
            core.step()
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "config": saved, "snapshot": snap}, ensure_ascii=False))
        elif args.cmd == "add-bonus":
            st = core.add_bonus_time(args.user, args.minutes)
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "state": st, "snapshot": snap}, ensure_ascii=False))
        elif args.cmd == "reset-usage":
            st = core.reset_today_usage(args.user)
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "state": st, "snapshot": snap}, ensure_ascii=False))
        elif args.cmd == "force-logout":
            core.terminate_user_sessions(
                args.user,
                f"Rodzic wymusił natychmiastowe wylogowanie użytkownika '{args.user}' z panelu PolonOS Opiekun.",
                async_mode=False,
            )
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "snapshot": snap}, ensure_ascii=False))
        elif args.cmd == "kill-process":
            pname = core.kill_user_process(args.user, args.pid, args.blacklist)
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "process": pname, "snapshot": snap}, ensure_ascii=False))
        elif args.cmd == "clear-logs":
            core.clear_logs()
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "snapshot": snap}, ensure_ascii=False))
        elif args.cmd == "create-user":
            cfg = core.create_child_user(args.user, args.fullname, args.password)
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "config": cfg, "snapshot": snap}, ensure_ascii=False))
        elif args.cmd == "get-activity":
            act = core.get_user_day_activity(args.user, args.day)
            act["ok"] = True
            print(json.dumps(act, ensure_ascii=False))
        elif args.cmd == "delete-activity":
            ids = json.loads(args.ids_json) if args.ids_json else []
            core.delete_user_activity(args.user, args.day, args.target, ids)
            act = core.get_user_day_activity(args.user, args.day)
            act["ok"] = True
            print(json.dumps(act, ensure_ascii=False))
        elif args.cmd == "start-daemon":
            subprocess.run(["systemctl", "daemon-reload"], check=False)
            subprocess.run(["systemctl", "enable", "--now", "polonos-opiekun-daemon.service"], check=False)
            snap = core.get_full_snapshot()
            print(json.dumps({"ok": True, "snapshot": snap}, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
