"""
Custom UI Widgets and Dialogs for PolonOS Opiekun.
Includes ToggleSwitch (matching PolonOS Kalendarz), UserAccountCard,
DesktopAppPickerDialog, CreateChildAccountDialog, and AboutDialog.
"""
import os
import subprocess
import qt_compat  # noqa: F401
from PySide6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QDialog, QLineEdit, QListWidget, QListWidgetItem, QProgressBar,
    QAbstractButton, QSizePolicy, QMessageBox, QFormLayout
)
from PySide6.QtCore import (
    Qt, QSize, Signal, Property, QPropertyAnimation, QEasingCurve, QRectF
)
from PySide6.QtGui import (
    QIcon, QPixmap, QColor, QPainter, QPen, QBrush, QFont, QCursor
)


def get_logo_path() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base_dir, "polonos-opiekun-logo.png"),
        os.path.join(base_dir, "..", "assets", "polonos-opiekun-logo.png"),
        os.path.join(base_dir, "..", "..", "polonos-opiekun.png"),
        "/opt/polonos-opiekun/src/ui/polonos-opiekun-logo.png",
        "/opt/polonos-opiekun/src/assets/polonos-opiekun-logo.png",
        "/usr/share/pixmaps/polonos-opiekun.png",
    ]
    for p in candidates:
        if os.path.exists(p):
            return os.path.abspath(p)
    return ""


def get_logo_pixmap(width: int = 48, height: int = 48) -> QPixmap:
    path = get_logo_path()
    if path:
        pm = QPixmap(path)
        if not pm.isNull():
            return pm.scaled(
                width,
                height,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
    return QPixmap()


def get_logo_icon() -> QIcon:
    path = get_logo_path()
    if path:
        return QIcon(path)
    return QIcon.fromTheme("security-high")


class ToggleSwitch(QAbstractButton):
    """
    Animated pill toggle switch matching PolonOS Kalendarz (#c22e45 crimson accent).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._offset = 3.0
        self._color_on = QColor("#c22e45")
        self._color_bg = QColor("#27272a")
        self._thumb_color = QColor("#ffffff")

        self.anim = QPropertyAnimation(self, b"offset", self)
        self.anim.setDuration(120)
        self.anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

    @Property(float)
    def offset(self):
        return self._offset

    @offset.setter
    def offset(self, val):
        self._offset = float(val)
        self.update()

    def sizeHint(self):
        return QSize(46, 22)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(0.0, 0.0, float(self.width()), float(self.height()))
        r = rect.height() / 2.0

        bg_color = self._color_on if self.isChecked() else self._color_bg
        painter.setBrush(QBrush(bg_color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, r, r)

        border_pen = QPen(
            QColor("#3f3f46") if not self.isChecked() else QColor("#c22e45"), 1
        )
        painter.setPen(border_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), r, r)

        thumb_size = self.height() - 6
        thumb_rect = QRectF(
            float(self._offset), 3.0, float(thumb_size), float(thumb_size)
        )
        painter.setBrush(QBrush(self._thumb_color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(thumb_rect)

    def nextCheckState(self):
        self.setChecked(not self.isChecked())

    def setChecked(self, checked: bool):
        super().setChecked(checked)
        start = self._offset
        end = float(self.sizeHint().width() - self.sizeHint().height() + 3) if checked else 3.0
        if self.isVisible():
            self.anim.stop()
            self.anim.setStartValue(start)
            self.anim.setEndValue(end)
            self.anim.start()
        else:
            self._offset = end
            self.update()


def format_seconds_hm(seconds: int) -> str:
    seconds = max(0, int(seconds))
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h} godz. {m:02d} min"
    if m > 0:
        return f"{m} min {s:02d} s"
    return f"{s} s"


class UserAccountCard(QFrame):
    """
    Sidebar card representing a user account on the computer.
    """

    clicked = Signal(str)  # username

    def __init__(self, user_data: dict, selected: bool = False, parent=None):
        super().__init__(parent)
        self.username = user_data["username"]
        self.setObjectName("user_card")
        self.setProperty("selected", "true" if selected else "false")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        # Row 1: Fullname/username + Online status dot
        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        is_online = user_data.get("is_online", False)
        dot_color = "#10b981" if is_online else "#52525b"
        lbl_dot = QLabel("●")
        lbl_dot.setStyleSheet(f"color: {dot_color}; font-size: 11px;")
        lbl_dot.setToolTip("Użytkownik zalogowany" if is_online else "Użytkownik wylogowany")
        top_row.addWidget(lbl_dot)

        fullname = user_data.get("fullname") or self.username
        display_title = f"{fullname}" if fullname == self.username else f"{fullname} ({self.username})"
        lbl_name = QLabel(display_title)
        lbl_name.setStyleSheet("color: #ffffff; font-weight: bold; font-size: 13px;")
        top_row.addWidget(lbl_name, 1)

        layout.addLayout(top_row)

        # Row 2: Badges (Protection status + Admin/Standard role)
        badge_row = QHBoxLayout()
        badge_row.setSpacing(6)

        cfg = user_data.get("config", {})
        enabled = cfg.get("enabled", False)
        locked = cfg.get("account_locked", False)

        if locked and enabled:
            badge_txt = "ZABLOKOWANE"
            badge_style = "background-color: #7f1d1d; color: #fecaca; border-radius: 4px; padding: 2px 6px; font-size: 10px; font-weight: bold;"
        elif enabled:
            badge_txt = "CHRONIONE"
            badge_style = "background-color: #9b1b30; color: #ffffff; border-radius: 4px; padding: 2px 6px; font-size: 10px; font-weight: bold;"
        else:
            badge_txt = "Bez nadzoru"
            badge_style = "background-color: #27272a; color: #a1a1aa; border-radius: 4px; padding: 2px 6px; font-size: 10px;"

        lbl_badge = QLabel(badge_txt)
        lbl_badge.setStyleSheet(badge_style)
        badge_row.addWidget(lbl_badge)

        role_txt = "Administrator" if user_data.get("is_admin") else "Konto standardowe"
        lbl_role = QLabel(role_txt)
        lbl_role.setStyleSheet("color: #71717a; font-size: 10px;")
        badge_row.addWidget(lbl_role)
        badge_row.addStretch()

        layout.addLayout(badge_row)

        # Row 3: Mini usage progress if protection is enabled
        if enabled and cfg.get("time_limit_enabled", True):
            used_sec = int(user_data.get("used_seconds", 0))
            eff_min = max(1, int(user_data.get("effective_limit_minutes", 120)))
            pct = min(100, int((used_sec / (eff_min * 60.0)) * 100))

            pbar = QProgressBar()
            pbar.setRange(0, 100)
            pbar.setValue(pct)
            pbar.setFixedHeight(6)
            pbar.setTextVisible(False)
            layout.addWidget(pbar)

            used_min = used_sec // 60
            lbl_time = QLabel(f"Dzisiaj: {used_min} min / {eff_min} min")
            lbl_time.setStyleSheet("color: #a1a1aa; font-size: 11px;")
            layout.addWidget(lbl_time)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.username)
        super().mousePressEvent(event)


class DesktopAppPickerDialog(QDialog):
    """
    Searchable modal dialog allowing the parent to pick installed desktop applications
    to add to the child's process blacklist.
    """

    def __init__(self, installed_apps: list, existing_blacklist: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Wybierz programy do zablokowania")
        self.resize(520, 560)
        self.setModal(True)

        self.installed_apps = installed_apps
        self.existing = {x.lower() for x in existing_blacklist}
        self.selected_binaries = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        lbl_title = QLabel("Zainstalowane aplikacje w systemie")
        lbl_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #ffffff;")
        layout.addWidget(lbl_title)

        lbl_desc = QLabel(
            "Zaznacz programy na liście poniżej, aby dodać ich pliki wykonywalne do czarnej listy dla wybranego konta dziecka."
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        layout.addWidget(lbl_desc)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Szukaj aplikacji po nazwie lub pliku wykonywalnym...")
        self.search_input.textChanged.connect(self._filter_list)
        layout.addWidget(self.search_input)

        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget, 1)

        for app in self.installed_apps:
            binary = app["binary"]
            name = app["name"]
            item = QListWidgetItem(f"{name}   ({binary})")
            item.setData(Qt.ItemDataRole.UserRole, binary)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            if binary in self.existing:
                item.setCheckState(Qt.CheckState.Checked)
            else:
                item.setCheckState(Qt.CheckState.Unchecked)
            icon_name = app.get("icon", "")
            if icon_name:
                if os.path.exists(icon_name):
                    item.setIcon(QIcon(icon_name))
                else:
                    item.setIcon(QIcon.fromTheme(icon_name, QIcon.fromTheme("application-x-executable")))
            self.list_widget.addItem(item)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        btn_cancel = QPushButton("Anuluj")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_add = QPushButton("Dodaj zaznaczone")
        btn_add.setObjectName("primary_btn")
        btn_add.clicked.connect(self._on_accept)
        btn_row.addWidget(btn_add)

        layout.addLayout(btn_row)

    def _filter_list(self, text: str):
        q = text.strip().lower()
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            item.setHidden(q not in item.text().lower())

    def _on_accept(self):
        chosen = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                chosen.append(item.data(Qt.ItemDataRole.UserRole))
        self.selected_binaries = chosen
        self.accept()


class CreateChildAccountDialog(QDialog):
    """
    Dialog allowing the parent to create a new standard Linux account for their child
    and immediately activate PolonOS Opiekun protection on it.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Utwórz nowe konto dziecka")
        self.resize(440, 340)
        self.setModal(True)

        self.username = ""
        self.fullname = ""
        self.password = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(14)

        lbl_title = QLabel("Nowe konto użytkownika dla dziecka")
        lbl_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #ffffff;")
        layout.addWidget(lbl_title)

        lbl_sub = QLabel(
            "Utworzone zostanie standardowe konto w systemie PolonOS (bez uprawnień administratora sudo) z automatycznie włączoną ochroną PolonOS Opiekun."
        )
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        layout.addWidget(lbl_sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_fullname = QLineEdit()
        self.inp_fullname.setPlaceholderText("np. Jaś Kowalski")
        form.addRow("Imię dziecka:", self.inp_fullname)

        self.inp_username = QLineEdit()
        self.inp_username.setPlaceholderText("np. jas (małe litery, bez polskich znaków)")
        form.addRow("Nazwa konta (login):", self.inp_username)

        self.inp_password = QLineEdit()
        self.inp_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_password.setPlaceholderText("Hasło logowania dziecka")
        form.addRow("Hasło:", self.inp_password)

        self.inp_password2 = QLineEdit()
        self.inp_password2.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_password2.setPlaceholderText("Powtórz hasło")
        form.addRow("Powtórz hasło:", self.inp_password2)

        layout.addLayout(form)
        layout.addStretch()

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        btn_cancel = QPushButton("Anuluj")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_create = QPushButton("Utwórz konto dziecka")
        btn_create.setObjectName("primary_btn")
        btn_create.clicked.connect(self._on_submit)
        btn_row.addWidget(btn_create)

        layout.addLayout(btn_row)

    def _on_submit(self):
        uname = self.inp_username.text().strip().lower()
        fname = self.inp_fullname.text().strip()
        pw1 = self.inp_password.text()
        pw2 = self.inp_password2.text()

        if not uname:
            QMessageBox.warning(self, "Błąd", "Podaj nazwę konta (login) dla dziecka.")
            return
        if not uname.replace("_", "").replace("-", "").isalnum():
            QMessageBox.warning(
                self,
                "Błąd",
                "Nazwa konta może zawierać tylko małe litery (a-z), cyfry, myślnik i podkreślenie.",
            )
            return
        if not pw1:
            QMessageBox.warning(self, "Błąd", "Podaj hasło dla nowego konta.")
            return
        if pw1 != pw2:
            QMessageBox.warning(self, "Błąd", "Wpisane hasła nie są identyczne.")
            return

        self.username = uname
        self.fullname = fname or uname
        self.password = pw1
        self.accept()


class AboutDialog(QDialog):
    """
    'O programie' dialog for PolonOS Opiekun.
    """

    @staticmethod
    def _get_installed_version() -> str:
        try:
            res = subprocess.run(
                ["dpkg-query", "-W", "-f=${Version}", "polonos-opiekun"],
                capture_output=True, text=True, timeout=3
            )
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
        except Exception:
            pass
        return "1.4.1"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("O programie PolonOS Opiekun")
        self.setFixedSize(460, 380)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl_logo = QLabel()
        lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pm = get_logo_pixmap(88, 88)
        if not pm.isNull():
            lbl_logo.setPixmap(pm)
        layout.addWidget(lbl_logo)

        lbl_title = QLabel("PolonOS Opiekun")
        lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_title.setStyleSheet("font-size: 22px; font-weight: bold; color: #ffffff;")
        layout.addWidget(lbl_title)

        lbl_ver = QLabel(f"Wersja {self._get_installed_version()}")
        lbl_ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_ver.setStyleSheet("font-size: 13px; color: #c22e45; font-weight: bold;")
        layout.addWidget(lbl_ver)

        lbl_desc = QLabel(
            "PolonOS Opiekun to program do kontroli rodzicielskiej umożliwiający "
            "zarządzanie kontami dzieci, wyznaczanie dziennych limitów czasu oraz transferu danych internetowych. "
            "Aplikacja pozwala również na blokowanie wybranych programów i stron internetowych "
            "oraz przeglądanie historii aktywności dziecka z możliwością zapisu raportu do pliku PDF."
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_desc.setStyleSheet("color: #d4d4d8; font-size: 13px; line-height: 1.5;")
        layout.addWidget(lbl_desc)

        layout.addStretch()

        btn_close = QPushButton("Zamknij")
        btn_close.setObjectName("primary_btn")
        btn_close.setFixedWidth(140)
        btn_close.clicked.connect(self.accept)

        btn_box = QHBoxLayout()
        btn_box.addStretch()
        btn_box.addWidget(btn_close)
        btn_box.addStretch()
        layout.addLayout(btn_box)
