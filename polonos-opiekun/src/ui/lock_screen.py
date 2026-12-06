#!/usr/bin/env python3
"""
PolonOS Opiekun 1.0 – Fullscreen Lock Screen Overlay for Child Accounts.

Replaces forceful display-server / session termination on time expiration,
bedtime schedule, or account lock so SDDM / Wayland / X11 never experiences
a black screen. Runs inside the child's active graphical session, blocks access
to the desktop, allows the parent to grant bonus time or unlock with the
system administrator password directly on screen, and provides clean native
logout / reboot / shutdown buttons.
"""
import os
import sys
import time
import fcntl
import shutil
import subprocess
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import qt_compat  # noqa: F401

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QFrame,
)

from backend.client import OpiekunClient
from ui.widgets import get_logo_pixmap, get_logo_icon, format_seconds_hm


class SecondaryMonitorBlanker(QWidget):
    """Covers secondary monitors when the main lock screen is active."""

    def __init__(self, screen):
        super().__init__()
        self._allow_close = False
        self.setWindowTitle("PolonOS Opiekun – Ekran Zablokowany")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet("background-color: #09090b; color: #71717a;")
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel("🔒 PolonOS Opiekun 1.0 – Ekran zablokowany")
        lbl.setStyleSheet("font-size: 22px; font-weight: bold; color: #a1a1aa;")
        lay.addWidget(lbl)
        if screen:
            self.setGeometry(screen.geometry())

    def closeEvent(self, event):
        if self._allow_close:
            event.accept()
        else:
            event.ignore()


class LockScreenWindow(QWidget):
    """
    Primary fullscreen lock overlay displayed on the child's session when:
    - Daily screen time is exhausted,
    - Current time is outside allowed hours, or
    - Parent locked the child's account.
    """

    def __init__(self):
        super().__init__()
        self._allow_close = False
        self.client = OpiekunClient()
        self.secondary_windows = []

        self.setWindowTitle("PolonOS Opiekun 1.0 – Blokada Ekranu")
        self.setWindowIcon(get_logo_icon())
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setStyleSheet(self._get_stylesheet())

        self._build_ui()
        self._refresh_status()

        # Keep window fullscreen & on top every 800ms
        self.keep_top_timer = QTimer(self)
        self.keep_top_timer.setInterval(800)
        self.keep_top_timer.timeout.connect(self._enforce_fullscreen)
        self.keep_top_timer.start()

        # Poll daemon status every 2 seconds (auto-closes if parent unlocked or added time)
        self.status_timer = QTimer(self)
        self.status_timer.setInterval(2000)
        self.status_timer.timeout.connect(self._refresh_status)
        self.status_timer.start()

    @staticmethod
    def _get_stylesheet() -> str:
        return """
        QWidget {
            background-color: #0d0d11;
            color: #f4f4f5;
            font-family: 'Roboto', 'Segoe UI', Ubuntu, sans-serif;
        }
        QFrame#main_card {
            background-color: #16161d;
            border: 2px solid #c22e45;
            border-radius: 16px;
        }
        QFrame#stat_pill {
            background-color: #1f1f29;
            border: 1px solid #2e2e3a;
            border-radius: 10px;
        }
        QFrame#parent_box {
            background-color: #1b1b24;
            border: 1px solid #3f3f4e;
            border-radius: 12px;
        }
        QLineEdit#pass_input {
            background-color: #101016;
            color: #ffffff;
            border: 2px solid #3f3f4e;
            border-radius: 8px;
            padding: 10px 14px;
            font-size: 15px;
        }
        QLineEdit#pass_input:focus {
            border: 2px solid #c22e45;
        }
        QPushButton.bonus_btn {
            background-color: #c22e45;
            color: #ffffff;
            border: 1px solid #e11d48;
            border-radius: 8px;
            padding: 10px 16px;
            font-size: 14px;
            font-weight: bold;
        }
        QPushButton.bonus_btn:hover {
            background-color: #e11d48;
        }
        QPushButton.unlock_btn {
            background-color: #059669;
            color: #ffffff;
            border: 1px solid #10b981;
            border-radius: 8px;
            padding: 10px 18px;
            font-size: 14px;
            font-weight: bold;
        }
        QPushButton.unlock_btn:hover {
            background-color: #10b981;
        }
        QPushButton.sys_btn {
            background-color: #272732;
            color: #e4e4e7;
            border: 1px solid #3f3f4e;
            border-radius: 8px;
            padding: 10px 18px;
            font-size: 14px;
            font-weight: 600;
        }
        QPushButton.sys_btn:hover {
            background-color: #323240;
            border-color: #71717a;
        }
        """

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 32, 32, 32)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame()
        card.setObjectName("main_card")
        card.setMinimumWidth(720)
        card.setMaximumWidth(840)
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(36, 30, 36, 30)
        c_lay.setSpacing(18)

        # Top Brand Row
        top_row = QHBoxLayout()
        top_row.setSpacing(14)
        logo_lbl = QLabel()
        logo_lbl.setStyleSheet("background: transparent;")
        pm = get_logo_pixmap(54, 54)
        if not pm.isNull():
            logo_lbl.setPixmap(pm)
        top_row.addWidget(logo_lbl)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(2)
        lbl_brand = QLabel("PolonOS Opiekun 1.0 – Kontrola Rodzicielska")
        lbl_brand.setStyleSheet("font-size: 18px; font-weight: bold; color: #ffffff; background: transparent;")
        self.lbl_user_badge = QLabel("Konto dziecka")
        self.lbl_user_badge.setStyleSheet("font-size: 13px; color: #a1a1aa; background: transparent;")
        brand_col.addWidget(lbl_brand)
        brand_col.addWidget(self.lbl_user_badge)
        top_row.addLayout(brand_col, 1)

        self.lbl_clock = QLabel(datetime.now().strftime("%H:%M"))
        self.lbl_clock.setStyleSheet("font-size: 24px; font-weight: bold; color: #f43f5e; background: transparent;")
        top_row.addWidget(self.lbl_clock)
        c_lay.addLayout(top_row)

        div1 = QFrame()
        div1.setFixedHeight(1)
        div1.setStyleSheet("background-color: #2e2e3a;")
        c_lay.addWidget(div1)

        # Main Reason Section
        self.lbl_reason_title = QLabel("⏱️ Koniec czasu na dzisiaj!")
        self.lbl_reason_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_reason_title.setStyleSheet(
            "font-size: 28px; font-weight: bold; color: #ffffff; background: transparent; margin-top: 4px;"
        )
        c_lay.addWidget(self.lbl_reason_title)

        self.lbl_reason_desc = QLabel(
            "Twój dzienny limit czasu korzystania z komputera został wyczerpany. "
            "Dostęp do pulpitu, gier oraz przeglądarki internetowej został zablokowany."
        )
        self.lbl_reason_desc.setWordWrap(True)
        self.lbl_reason_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_reason_desc.setStyleSheet(
            "font-size: 15px; color: #d4d4d8; background: transparent; line-height: 1.4;"
        )
        c_lay.addWidget(self.lbl_reason_desc)

        # Stats Row
        stats_row = QHBoxLayout()
        stats_row.setSpacing(14)

        p1 = QFrame()
        p1.setObjectName("stat_pill")
        p1_l = QVBoxLayout(p1)
        p1_l.setContentsMargins(16, 12, 16, 12)
        lbl_p1_t = QLabel("Wykorzystany czas dzisiaj")
        lbl_p1_t.setStyleSheet("font-size: 12px; color: #a1a1aa; background: transparent;")
        self.lbl_stat_used = QLabel("0 min")
        self.lbl_stat_used.setStyleSheet("font-size: 18px; font-weight: bold; color: #ffffff; background: transparent;")
        p1_l.addWidget(lbl_p1_t)
        p1_l.addWidget(self.lbl_stat_used)
        stats_row.addWidget(p1, 1)

        p2 = QFrame()
        p2.setObjectName("stat_pill")
        p2_l = QVBoxLayout(p2)
        p2_l.setContentsMargins(16, 12, 16, 12)
        lbl_p2_t = QLabel("Dzienny limit czasu")
        lbl_p2_t.setStyleSheet("font-size: 12px; color: #a1a1aa; background: transparent;")
        self.lbl_stat_limit = QLabel("2 godz. 00 min")
        self.lbl_stat_limit.setStyleSheet("font-size: 18px; font-weight: bold; color: #f43f5e; background: transparent;")
        p2_l.addWidget(lbl_p2_t)
        p2_l.addWidget(self.lbl_stat_limit)
        stats_row.addWidget(p2, 1)

        p3 = QFrame()
        p3.setObjectName("stat_pill")
        p3_l = QVBoxLayout(p3)
        p3_l.setContentsMargins(16, 12, 16, 12)
        lbl_p3_t = QLabel("Dozwolone godziny")
        lbl_p3_t.setStyleSheet("font-size: 12px; color: #a1a1aa; background: transparent;")
        self.lbl_stat_hours = QLabel("Całą dobę")
        self.lbl_stat_hours.setStyleSheet("font-size: 18px; font-weight: bold; color: #ffffff; background: transparent;")
        p3_l.addWidget(lbl_p3_t)
        p3_l.addWidget(self.lbl_stat_hours)
        stats_row.addWidget(p3, 1)

        c_lay.addLayout(stats_row)

        # Parent Unlock & Bonus Time Box
        p_box = QFrame()
        p_box.setObjectName("parent_box")
        p_lay = QVBoxLayout(p_box)
        p_lay.setContentsMargins(20, 16, 20, 16)
        p_lay.setSpacing(12)

        lbl_pt = QLabel("🔑 Odblokowanie przez rodzica (Hasło administratora systemu)")
        lbl_pt.setStyleSheet("font-size: 15px; font-weight: bold; color: #ffffff; background: transparent;")
        p_lay.addWidget(lbl_pt)

        lbl_pd = QLabel(
            "Wpisz hasło administratora systemu (rodzica) i kliknij wybrany przycisk, "
            "aby od razu przyznać dziecku dodatkowy czas lub odblokować konto na dziś:"
        )
        lbl_pd.setWordWrap(True)
        lbl_pd.setStyleSheet("font-size: 13px; color: #a1a1aa; background: transparent;")
        p_lay.addWidget(lbl_pd)

        self.inp_admin_pass = QLineEdit()
        self.inp_admin_pass.setObjectName("pass_input")
        self.inp_admin_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_admin_pass.setPlaceholderText("Wpisz tutaj hasło administratora systemu (rodzica)...")
        self.inp_admin_pass.returnPressed.connect(lambda: self._on_parent_action("bonus", 30))
        p_lay.addWidget(self.inp_admin_pass)

        btn_bonus_row = QHBoxLayout()
        btn_bonus_row.setSpacing(10)

        for mins, txt in [(15, "+ 15 min czasu"), (30, "+ 30 min czasu"), (60, "+ 1 godzina czasu")]:
            b = QPushButton(txt)
            b.setProperty("class", "bonus_btn")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c=False, m=mins: self._on_parent_action("bonus", m))
            btn_bonus_row.addWidget(b)

        btn_unlock_all = QPushButton("🔓 Odblokuj konto na dziś")
        btn_unlock_all.setProperty("class", "unlock_btn")
        btn_unlock_all.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_unlock_all.clicked.connect(lambda: self._on_parent_action("unlock_today", 0))
        btn_bonus_row.addWidget(btn_unlock_all)

        p_lay.addLayout(btn_bonus_row)

        self.lbl_feedback = QLabel("")
        self.lbl_feedback.setStyleSheet("font-size: 13px; font-weight: bold; color: #f87171; background: transparent;")
        self.lbl_feedback.setVisible(False)
        p_lay.addWidget(self.lbl_feedback)

        c_lay.addWidget(p_box)

        # Bottom Power / Session Actions Row
        sys_row = QHBoxLayout()
        sys_row.setSpacing(12)

        btn_logout = QPushButton("🔄 Wyloguj z konta dziecka (Zmień użytkownika)")
        btn_logout.setProperty("class", "sys_btn")
        btn_logout.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_logout.clicked.connect(self._on_clean_logout_clicked)
        sys_row.addWidget(btn_logout, 1)

        btn_reboot = QPushButton("↻ Uruchom ponownie")
        btn_reboot.setProperty("class", "sys_btn")
        btn_reboot.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_reboot.clicked.connect(self._on_reboot_clicked)
        sys_row.addWidget(btn_reboot)

        btn_poweroff = QPushButton("⏻ Wyłącz komputer")
        btn_poweroff.setProperty("class", "sys_btn")
        btn_poweroff.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_poweroff.clicked.connect(self._on_poweroff_clicked)
        sys_row.addWidget(btn_poweroff)

        c_lay.addLayout(sys_row)

        root.addWidget(card)

    def show_across_all_screens(self):
        app = QApplication.instance()
        screens = app.screens() if app else []
        if screens:
            self.setGeometry(screens[0].geometry())
            for s in screens[1:]:
                w = SecondaryMonitorBlanker(s)
                w.showFullScreen()
                self.secondary_windows.append(w)
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.inp_admin_pass.setFocus()

    def _enforce_fullscreen(self):
        self.lbl_clock.setText(datetime.now().strftime("%H:%M"))
        if not self.isFullScreen():
            self.showFullScreen()
        self.raise_()

    def _refresh_status(self):
        try:
            st = self.client.get_my_status()
            if st.get("is_admin", False) or not st.get("enabled", False):
                self._close_and_exit()
                return

            if not st.get("screen_blocked", False):
                # Parent unlocked the account or added time!
                self._close_and_exit()
                return

            uname = st.get("username", "")
            fname = st.get("fullname") or uname
            self.lbl_user_badge.setText(f"Zablokowane konto użytkownika: {fname} ({uname})")

            used_sec = int(st.get("used_seconds", 0))
            eff_min = int(st.get("effective_limit_minutes", 120))
            self.lbl_stat_used.setText(format_seconds_hm(used_sec))
            self.lbl_stat_limit.setText(format_seconds_hm(eff_min * 60))

            if st.get("allowed_hours_enabled", False):
                sh = st.get("allowed_start", "08:00")
                eh = st.get("allowed_end", "20:00")
                self.lbl_stat_hours.setText(f"{sh} – {eh}")
            else:
                self.lbl_stat_hours.setText("Całą dobę")

            reason_code = st.get("block_reason_code", "time_limit")
            if reason_code == "account_locked":
                self.lbl_reason_title.setText("🔒 Konto zostało zablokowane przez rodzica")
                self.lbl_reason_desc.setText(
                    "Rodzic włączył blokadę dostępu do tego konta. "
                    "Aby korzystać z komputera, poproś rodzica o odblokowanie konta."
                )
            elif reason_code == "allowed_hours":
                sh = st.get("allowed_start", "08:00")
                eh = st.get("allowed_end", "20:00")
                self.lbl_reason_title.setText("🌙 Poza dozwolonymi godzinami korzystania!")
                self.lbl_reason_desc.setText(
                    f"Korzystanie z komputera jest dozwolone tylko w godzinach {sh} – {eh}. "
                    "Poza wyznaczonym czasem ekran konta dziecka jest zablokowany."
                )
            else:
                self.lbl_reason_title.setText("⏱️ Koniec czasu na dzisiaj!")
                self.lbl_reason_desc.setText(
                    f"Wykorzystano cały dzisiejszy limit czasu przy komputerze ({eff_min} min). "
                    "Rodzic może dodać dodatkowy czas poniżej lub możesz wylogować się z konta."
                )
        except Exception:
            pass

    def _on_parent_action(self, action: str, minutes: int):
        pwd_text = self.inp_admin_pass.text()
        if not pwd_text:
            self.lbl_feedback.setText("⚠️ Wpisz najpierw hasło administratora systemu (rodzica).")
            self.lbl_feedback.setStyleSheet("font-size: 13px; font-weight: bold; color: #fbbf24; background: transparent;")
            self.lbl_feedback.setVisible(True)
            self.inp_admin_pass.setFocus()
            return

        ok, err = self.client.parent_quick_unlock(pwd_text, action, minutes)
        if ok:
            self.lbl_feedback.setText("✓ Odblokowano! Przywracanie pulpitu...")
            self.lbl_feedback.setStyleSheet("font-size: 13px; font-weight: bold; color: #10b981; background: transparent;")
            self.lbl_feedback.setVisible(True)
            self._close_and_exit()
        else:
            self.lbl_feedback.setText(f"❌ {err or 'Nieprawidłowe hasło administratora.'}")
            self.lbl_feedback.setStyleSheet("font-size: 13px; font-weight: bold; color: #f87171; background: transparent;")
            self.lbl_feedback.setVisible(True)
            self.inp_admin_pass.selectAll()
            self.inp_admin_pass.setFocus()

    def _on_clean_logout_clicked(self):
        """
        Writes a grace file so the daemon does not re-open the lock screen during logout,
        closes the lock screen window cleanly, and requests native desktop session logout
        from inside the user's own session (just like clicking Logout in the KDE Start Menu).
        """
        uid = os.getuid()
        try:
            with open(f"/tmp/.opiekun_logout_grace_{uid}", "w", encoding="utf-8") as f:
                f.write(str(time.time()))
        except Exception:
            pass

        self._allow_close = True
        for w in self.secondary_windows:
            w._allow_close = True
            w.close()
        self.close()
        QApplication.processEvents()

        # Trigger standard native KDE Plasma / desktop logout from inside the user session
        cmds = []
        for qbin in ("qdbus6", "qdbus", "/usr/lib/qt6/bin/qdbus", "/usr/bin/qdbus"):
            if shutil.which(qbin) or os.path.exists(qbin):
                cmds.append([qbin, "org.kde.Shutdown", "/Shutdown", "logout"])
                cmds.append([qbin, "org.kde.ksmserver", "/KSMServer", "logout", "0", "0", "2"])
                break
        if shutil.which("dbus-send"):
            cmds.extend([
                ["dbus-send", "--session", "--type=method_call", "--dest=org.kde.Shutdown", "/Shutdown", "org.kde.Shutdown.logout"],
                ["dbus-send", "--session", "--type=method_call", "--dest=org.kde.ksmserver", "/KSMServer", "org.kde.KSMServerInterface.logout", "int32:0", "int32:0", "int32:2"],
                ["dbus-send", "--session", "--type=method_call", "--dest=org.gnome.SessionManager", "/org/gnome/SessionManager", "org.gnome.SessionManager.Logout", "uint32:1"],
                ["dbus-send", "--session", "--type=method_call", "--dest=org.xfce.SessionManager", "/org/xfce/SessionManager", "org.xfce.Session.Manager.Logout", "boolean:false", "boolean:false"],
            ])
        for c in cmds:
            try:
                subprocess.Popen(c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass

        QApplication.quit()
        sys.exit(0)

    def _on_reboot_clicked(self):
        try:
            subprocess.Popen(["systemctl", "reboot"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def _on_poweroff_clicked(self):
        try:
            subprocess.Popen(["systemctl", "poweroff"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def _close_and_exit(self):
        self._allow_close = True
        for w in self.secondary_windows:
            w._allow_close = True
            w.close()
        self.close()
        QApplication.quit()
        sys.exit(0)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            event.ignore()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event):
        if self._allow_close:
            event.accept()
        else:
            event.ignore()


def main():
    uid = os.getuid()
    lock_file_path = f"/tmp/.polonos_opiekun_lockscreen_{uid}.lock"
    lock_fp = open(lock_file_path, "w")
    try:
        fcntl.flock(lock_fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        # Another instance is already running for this UID
        sys.exit(0)

    app = QApplication(sys.argv)
    app.setApplicationName("PolonOS Opiekun – Blokada Ekranu")
    win = LockScreenWindow()
    win.show_across_all_screens()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
