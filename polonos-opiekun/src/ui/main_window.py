"""
Main Control Panel Window for PolonOS Opiekun 1.0 (Parental Control GUI).
Designed in PySide6 (Qt6) with the dark theme of PolonOS Kalendarz and Roboto font.
"""
import os
import pwd
import html
import shutil
import subprocess
import qt_compat  # noqa: F401
from datetime import datetime
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QTabWidget, QLineEdit, QSpinBox, QTimeEdit,
    QSlider, QCheckBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox, QProgressBar, QGridLayout, QStackedWidget,
    QComboBox, QFileDialog
)
from PySide6.QtCore import Qt, QTimer, QTime, QUrl, QMarginsF
from PySide6.QtGui import (
    QColor, QFont, QDesktopServices, QPdfWriter, QTextDocument, QPageSize, QPageLayout, QCursor
)

from ui.styles import POLONOS_OPIEKUN_DARK_STYLE
from ui.widgets import (
    get_logo_pixmap, get_logo_icon, ToggleSwitch, UserAccountCard,
    DesktopAppPickerDialog, CreateChildAccountDialog, AboutDialog,
    format_seconds_hm
)
from backend.client import OpiekunClient, get_installed_desktop_apps

# Candidate preset definitions for games, launchers, communicators, browsers, and tools.
# Only presets whose binaries are actually installed on the system will be displayed.
APP_PRESETS = [
    ("🎮 Steam", ["steam", "steamwebhelper"]),
    ("🎮 Heroic Games", ["heroic"]),
    ("🎮 Lutris", ["lutris"]),
    ("⛏ Minecraft", ["minecraft-launcher", "prismlauncher"]),
    ("⚙ Gry Wine / Proton", ["wine", "wine64", "wineserver"]),
    ("✉ Discord", ["discord", "vesktop", "webcord"]),
    ("✉ Telegram", ["telegram-desktop", "telegram"]),
    ("✉ Signal", ["signal-desktop", "signal"]),
    ("🌐 Firefox", ["firefox", "firefox-esr"]),
    ("🌐 Chrome / Chromium", ["chrome", "chromium", "chromium-browser", "google-chrome", "google-chrome-stable"]),
    ("🌐 Opera", ["opera"]),
    ("🌐 Brave", ["brave", "brave-browser"]),
    ("🎬 VLC Media Player", ["vlc"]),
    ("🎨 GIMP", ["gimp"]),
    ("💻 Terminale", ["konsole", "gnome-terminal", "xfce4-terminal", "xterm", "qterminal"]),
]


def get_installed_app_presets() -> list:
    """
    Filters APP_PRESETS so ONLY applications actually installed on the system are returned.
    """
    desktop_bins = set()
    try:
        for app in get_installed_desktop_apps():
            b = (app.get("binary") or "").strip().lower()
            if b:
                desktop_bins.add(b)
    except Exception:
        pass

    installed_presets = []
    for label, binaries in APP_PRESETS:
        present_bins = []
        for b in binaries:
            b_low = b.lower()
            if (
                shutil.which(b_low)
                or b_low in desktop_bins
                or os.path.exists(f"/usr/bin/{b_low}")
                or os.path.exists(f"/usr/games/{b_low}")
                or os.path.exists(f"/snap/bin/{b_low}")
            ):
                present_bins.append(b_low)
        if present_bins:
            # Keep the full binary group for effective blocking when at least one binary is installed
            installed_presets.append((label, binaries))
    return installed_presets


class MainWindow(QMainWindow):
    """
    PolonOS Opiekun 1.0 - Parental Control Main Window.
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PolonOS Opiekun 1.0 – Kontrola Rodzicielska")
        self.resize(1200, 800)
        self.setMinimumSize(1000, 650)
        self.setWindowIcon(get_logo_icon())
        self.setStyleSheet(POLONOS_OPIEKUN_DARK_STYLE)

        self.client = OpiekunClient()
        self.snapshot = {"users": [], "logs": [], "daemon_running": False}
        self.selected_username = None
        self.current_working_config = None
        self.current_activity_data = {"apps": [], "web": [], "available_days": []}
        self._unsaved_changes = False
        self._loading_ui = False
        self._blink_phase = False

        # Gentle blink timer for unsaved changes button
        self.save_blink_timer = QTimer(self)
        self.save_blink_timer.setInterval(550)
        self.save_blink_timer.timeout.connect(self._on_save_button_blink_tick)

        self._init_ui()
        self._update_save_button_state()

        # Start in locked view unless running directly as root (UID 0)
        if self.client.admin_unlocked:
            self.root_stack.setCurrentIndex(1)
            self.refresh_all(load_config_into_form=True)
        else:
            self.root_stack.setCurrentIndex(0)
            self._refresh_child_view()

        # Live refresh timer every 3 seconds
        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(3000)
        self.poll_timer.timeout.connect(self._on_periodic_refresh)
        self.poll_timer.start()

    # ------------------------------------------------------------------
    # UI Construction (Stacked: Page 0 = Locked/Child View, Page 1 = Parent Panel)
    # ------------------------------------------------------------------
    def _init_ui(self):
        self.root_stack = QStackedWidget()
        self.setCentralWidget(self.root_stack)

        # Page 0: Locked View (Child View for children / Login screen for parent/admin)
        self.page_child_view = self._build_child_view_page()
        self.root_stack.addWidget(self.page_child_view)

        # Page 1: Full Parent Control Panel (Panel Rodzica)
        self.page_parent_panel = self._build_parent_panel_page()
        self.root_stack.addWidget(self.page_parent_panel)

    def _build_child_view_page(self) -> QWidget:
        """
        Builds the unauthenticated initial page:
        - Top bar has ONLY the 'O programie' button on the right.
        - For a parent/admin account: shows 'Konto rodzica (nazwa_użytkownika)',
          'Zarządzanie kontami dzieci' box (without lock emoji), larger description font,
          and red button 'Zaloguj hasłem administratora systemu' (without lock emoji).
        - For a child account: shows ONLY that child's own remaining screen time and allowed hours.
        """
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        # Top Bar (Only 'O programie' button on the right, removed 'Panel Rodzica (Zaloguj)')
        top_bar = QFrame()
        top_bar.setObjectName("top_bar")
        tb_layout = QHBoxLayout(top_bar)
        tb_layout.setContentsMargins(24, 14, 24, 14)
        tb_layout.setSpacing(14)

        logo_lbl = QLabel()
        logo_pm = get_logo_pixmap(42, 42)
        if not logo_pm.isNull():
            logo_lbl.setPixmap(logo_pm)
        tb_layout.addWidget(logo_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        lbl_t = QLabel("PolonOS Opiekun 1.0")
        lbl_t.setStyleSheet("font-size: 18px; font-weight: bold; color: #ffffff;")
        self.lbl_child_topbar_sub = QLabel("System kontroli rodzicielskiej PolonOS")
        self.lbl_child_topbar_sub.setStyleSheet("font-size: 12px; color: #a1a1aa;")
        title_col.addWidget(lbl_t)
        title_col.addWidget(self.lbl_child_topbar_sub)
        tb_layout.addLayout(title_col, 1)

        btn_about = QPushButton("O programie")
        btn_about.clicked.connect(self._on_about_clicked)
        tb_layout.addWidget(btn_about)

        page_layout.addWidget(top_bar)

        # Centered Card Container
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(32, 32, 32, 32)
        body_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame()
        card.setObjectName("card_frame")
        card.setMinimumWidth(680)
        card.setMaximumWidth(780)
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(32, 28, 32, 28)
        c_layout.setSpacing(18)

        # Header Row inside Card
        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(16)

        big_logo = QLabel()
        big_pm = get_logo_pixmap(64, 64)
        if not big_pm.isNull():
            big_logo.setPixmap(big_pm)
        hdr_row.addWidget(big_logo)

        u_col = QVBoxLayout()
        u_col.setSpacing(4)
        self.lbl_child_greeting = QLabel("Konto rodzica")
        self.lbl_child_greeting.setStyleSheet("font-size: 20px; font-weight: bold; color: #ffffff;")
        self.lbl_child_status_badge = QLabel("Sprawdzanie statusu...")
        self.lbl_child_status_badge.setStyleSheet("font-size: 13px; color: #c22e45; font-weight: bold;")
        u_col.addWidget(self.lbl_child_greeting)
        u_col.addWidget(self.lbl_child_status_badge)
        hdr_row.addLayout(u_col, 1)

        c_layout.addLayout(hdr_row)

        # Divider
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet("background-color: #2d2d2d;")
        c_layout.addWidget(div)

        # Child-Only Time Stats Container (Hidden when logged into a Parent/Admin/Root account!)
        self.child_stats_widget = QWidget()
        cs_layout = QVBoxLayout(self.child_stats_widget)
        cs_layout.setContentsMargins(0, 0, 0, 0)
        cs_layout.setSpacing(14)

        stats_grid = QGridLayout()
        stats_grid.setSpacing(14)
        stats_grid.setColumnStretch(0, 1)
        stats_grid.setColumnStretch(1, 1)
        stats_grid.setColumnStretch(2, 1)

        # Tile 1: Remaining time today
        t1 = QFrame()
        t1.setObjectName("stat_card")
        t1_l = QVBoxLayout(t1)
        t1_l.setContentsMargins(16, 14, 16, 14)
        lbl_t1_h = QLabel("Pozostały czas na dziś")
        lbl_t1_h.setObjectName("stat_card_title")
        self.lbl_child_remaining = QLabel("Bez limitu")
        self.lbl_child_remaining.setObjectName("stat_card_value")
        t1_l.addWidget(lbl_t1_h)
        t1_l.addWidget(self.lbl_child_remaining)
        stats_grid.addWidget(t1, 0, 0)

        # Tile 2: Used time today
        t2 = QFrame()
        t2.setObjectName("stat_card")
        t2_l = QVBoxLayout(t2)
        t2_l.setContentsMargins(16, 14, 16, 14)
        lbl_t2_h = QLabel("Wykorzystany czas")
        lbl_t2_h.setObjectName("stat_card_title")
        self.lbl_child_used = QLabel("0 min")
        self.lbl_child_used.setObjectName("stat_card_value")
        t2_l.addWidget(lbl_t2_h)
        t2_l.addWidget(self.lbl_child_used)
        stats_grid.addWidget(t2, 0, 1)

        # Tile 3: Allowed hours window
        t3 = QFrame()
        t3.setObjectName("stat_card")
        t3_l = QVBoxLayout(t3)
        t3_l.setContentsMargins(16, 14, 16, 14)
        lbl_t3_h = QLabel("Dozwolone godziny")
        lbl_t3_h.setObjectName("stat_card_title")
        self.lbl_child_hours = QLabel("Całą dobę")
        self.lbl_child_hours.setObjectName("stat_card_value")
        t3_l.addWidget(lbl_t3_h)
        t3_l.addWidget(self.lbl_child_hours)
        stats_grid.addWidget(t3, 0, 2)

        cs_layout.addLayout(stats_grid)

        self.child_pbar = QProgressBar()
        self.child_pbar.setRange(0, 100)
        self.child_pbar.setValue(0)
        self.child_pbar.setFixedHeight(22)
        cs_layout.addWidget(self.child_pbar)

        # Child Data Transfer Limit Container (Shown when data_limit_enabled is True for this child)
        self.child_data_widget = QWidget()
        cd_layout = QVBoxLayout(self.child_data_widget)
        cd_layout.setContentsMargins(0, 4, 0, 0)
        cd_layout.setSpacing(10)

        data_grid = QGridLayout()
        data_grid.setSpacing(14)
        data_grid.setColumnStretch(0, 1)
        data_grid.setColumnStretch(1, 1)

        dt1 = QFrame()
        dt1.setObjectName("stat_card")
        dt1_l = QVBoxLayout(dt1)
        dt1_l.setContentsMargins(16, 12, 16, 12)
        lbl_dt1_h = QLabel("Pozostały transfer danych na dziś")
        lbl_dt1_h.setObjectName("stat_card_title")
        self.lbl_child_data_remaining = QLabel("Bez limitu")
        self.lbl_child_data_remaining.setObjectName("stat_card_value")
        dt1_l.addWidget(lbl_dt1_h)
        dt1_l.addWidget(self.lbl_child_data_remaining)
        data_grid.addWidget(dt1, 0, 0)

        dt2 = QFrame()
        dt2.setObjectName("stat_card")
        dt2_l = QVBoxLayout(dt2)
        dt2_l.setContentsMargins(16, 12, 16, 12)
        lbl_dt2_h = QLabel("Wykorzystany transfer danych")
        lbl_dt2_h.setObjectName("stat_card_title")
        self.lbl_child_data_used = QLabel("0.0 MB")
        self.lbl_child_data_used.setObjectName("stat_card_value")
        dt2_l.addWidget(lbl_dt2_h)
        dt2_l.addWidget(self.lbl_child_data_used)
        data_grid.addWidget(dt2, 0, 1)

        cd_layout.addLayout(data_grid)

        self.child_data_pbar = QProgressBar()
        self.child_data_pbar.setRange(0, 100)
        self.child_data_pbar.setValue(0)
        self.child_data_pbar.setFixedHeight(22)
        cd_layout.addWidget(self.child_data_pbar)

        self.child_data_widget.setVisible(False)
        cs_layout.addWidget(self.child_data_widget)

        c_layout.addWidget(self.child_stats_widget)

        # Security / Info Box
        sec_box = QFrame()
        sec_box.setObjectName("sec_box")
        sec_box.setStyleSheet(
            "QFrame#sec_box { background-color: #161616; border: 1px solid #2d2d2d; border-radius: 8px; }"
        )
        sec_layout = QVBoxLayout(sec_box)
        sec_layout.setContentsMargins(18, 14, 18, 14)
        sec_layout.setSpacing(6)
        self.lbl_sec_title = QLabel("Zarządzanie kontami dzieci")
        self.lbl_sec_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #ffffff;")
        self.lbl_sec_desc = QLabel(
            "Zaloguj się hasłem administratora systemu. Będzie można wówczas utworzyć nowe konto dziecka lub skonfigurować limity dla istniejących już kont."
        )
        self.lbl_sec_desc.setWordWrap(True)
        self.lbl_sec_desc.setStyleSheet("font-size: 14px; color: #d4d4d8; line-height: 1.4;")
        sec_layout.addWidget(self.lbl_sec_title)
        sec_layout.addWidget(self.lbl_sec_desc)
        c_layout.addWidget(sec_box)

        # Bottom Action Row
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_unlock_main = QPushButton("Zaloguj hasłem administratora systemu")
        self.btn_unlock_main.setObjectName("primary_btn")
        self.btn_unlock_main.setMinimumHeight(42)
        self.btn_unlock_main.setMinimumWidth(340)
        self.btn_unlock_main.clicked.connect(self._on_unlock_parent_panel_clicked)
        btn_row.addWidget(self.btn_unlock_main)
        btn_row.addStretch()
        c_layout.addLayout(btn_row)

        body_layout.addWidget(card)
        page_layout.addWidget(body, 1)
        return page

    def _build_parent_panel_page(self) -> QWidget:
        central = QWidget()
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ================= LEFT SIDEBAR =================
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        # 1. Brand Header inside Sidebar
        brand_frame = QFrame()
        brand_frame.setObjectName("sidebar_header")
        brand_layout = QHBoxLayout(brand_frame)
        brand_layout.setContentsMargins(16, 16, 16, 16)
        brand_layout.setSpacing(12)

        logo_lbl = QLabel()
        logo_pm = get_logo_pixmap(46, 46)
        if not logo_pm.isNull():
            logo_lbl.setPixmap(logo_pm)
        brand_layout.addWidget(logo_lbl)

        brand_text_layout = QVBoxLayout()
        brand_text_layout.setSpacing(2)
        lbl_app_name = QLabel("PolonOS Opiekun")
        lbl_app_name.setStyleSheet("font-size: 17px; font-weight: bold; color: #ffffff;")
        lbl_app_sub = QLabel("Panel Rodzica 1.0")
        lbl_app_sub.setStyleSheet("font-size: 11px; color: #c22e45; font-weight: 600;")
        brand_text_layout.addWidget(lbl_app_name)
        brand_text_layout.addWidget(lbl_app_sub)
        brand_layout.addLayout(brand_text_layout, 1)

        sidebar_layout.addWidget(brand_frame)

        # 2. Daemon Service Status Box in Sidebar
        daemon_box = QFrame()
        daemon_box.setStyleSheet(
            "QFrame { background-color: #161616; border-bottom: 1px solid #2d2d2d; }"
        )
        daemon_layout = QVBoxLayout(daemon_box)
        daemon_layout.setContentsMargins(16, 10, 16, 10)
        daemon_layout.setSpacing(6)

        daemon_row = QHBoxLayout()
        daemon_row.setSpacing(8)
        self.lbl_daemon_status = QLabel("● Sprawdzanie...")
        self.lbl_daemon_status.setStyleSheet("font-size: 12px; font-weight: bold; color: #a1a1aa;")
        daemon_row.addWidget(self.lbl_daemon_status, 1)

        self.btn_start_daemon = QPushButton("Włącz usługę")
        self.btn_start_daemon.setProperty("class", "table_btn")
        self.btn_start_daemon.setVisible(False)
        self.btn_start_daemon.clicked.connect(self._on_start_daemon_clicked)
        daemon_row.addWidget(self.btn_start_daemon)
        daemon_layout.addLayout(daemon_row)

        sidebar_layout.addWidget(daemon_box)

        # 3. TOP SIDEBAR ACTIONS: Create Child Account & Refresh Buttons
        sidebar_top_actions = QFrame()
        sidebar_top_actions.setObjectName("sidebar_top_actions")
        sidebar_top_actions.setStyleSheet(
            "QFrame#sidebar_top_actions { border-bottom: 1px solid #2d2d2d; background-color: #181818; }"
        )
        sta_layout = QVBoxLayout(sidebar_top_actions)
        sta_layout.setContentsMargins(14, 12, 14, 12)
        sta_layout.setSpacing(8)

        self.btn_new_child = QPushButton("+ Utwórz konto dziecka")
        self.btn_new_child.setObjectName("primary_btn")
        self.btn_new_child.clicked.connect(self._on_create_child_clicked)
        sta_layout.addWidget(self.btn_new_child)

        self.btn_refresh_users = QPushButton("↻ Odśwież stan kont")
        self.btn_refresh_users.clicked.connect(lambda: self.refresh_all(load_config_into_form=False))
        sta_layout.addWidget(self.btn_refresh_users)

        sidebar_layout.addWidget(sidebar_top_actions)

        # 4. Accounts Section Header
        acc_hdr = QHBoxLayout()
        acc_hdr.setContentsMargins(16, 12, 16, 6)
        self.lbl_acc_sec = QLabel("KONTA UŻYTKOWNIKÓW (0)")
        self.lbl_acc_sec.setObjectName("sidebar_section_label")
        acc_hdr.addWidget(self.lbl_acc_sec)
        acc_hdr.addStretch()
        sidebar_layout.addLayout(acc_hdr)

        # 5. Scrollable Accounts List
        self.users_scroll = QScrollArea()
        self.users_scroll.setWidgetResizable(True)
        self.users_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.users_container = QWidget()
        self.users_container.setObjectName("sidebar_scroll_content")
        self.users_list_layout = QVBoxLayout(self.users_container)
        self.users_list_layout.setContentsMargins(12, 4, 12, 12)
        self.users_list_layout.setSpacing(8)
        self.users_list_layout.addStretch()
        self.users_scroll.setWidget(self.users_container)
        sidebar_layout.addWidget(self.users_scroll, 1)

        root_layout.addWidget(self.sidebar)

        # ================= RIGHT MAIN PANEL =================
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # Top Bar (#top_bar)
        top_bar = QFrame()
        top_bar.setObjectName("top_bar")
        top_bar_layout = QHBoxLayout(top_bar)
        top_bar_layout.setContentsMargins(24, 14, 24, 14)
        top_bar_layout.setSpacing(12)

        user_title_col = QVBoxLayout()
        user_title_col.setSpacing(2)
        self.lbl_selected_user_title = QLabel("Panel Sterowania Rodzica")
        self.lbl_selected_user_title.setObjectName("top_bar_title")
        self.lbl_selected_user_sub = QLabel("Wybierz konto użytkownika z listy po lewej stronie")
        self.lbl_selected_user_sub.setObjectName("top_bar_subtitle")
        user_title_col.addWidget(self.lbl_selected_user_title)
        user_title_col.addWidget(self.lbl_selected_user_sub)
        top_bar_layout.addLayout(user_title_col, 1)

        # Lock Parent Panel Button
        self.btn_lock_panel = QPushButton("Zablokuj panel")
        self.btn_lock_panel.setToolTip(
            "Zablokuj Panel Rodzica i wyloguj z trybu administracyjnego."
        )
        self.btn_lock_panel.clicked.connect(self._on_lock_parent_panel_clicked)
        top_bar_layout.addWidget(self.btn_lock_panel)

        # Save Config Button (Only visible when a child account is selected)
        self.btn_save_config = QPushButton("✓ Zapisz ustawienia")
        self.btn_save_config.setObjectName("primary_btn")
        self.btn_save_config.setVisible(False)
        self.btn_save_config.clicked.connect(self._on_save_config_clicked)
        top_bar_layout.addWidget(self.btn_save_config)

        # About Button
        btn_about = QPushButton("O programie")
        btn_about.clicked.connect(self._on_about_clicked)
        top_bar_layout.addWidget(btn_about)

        right_layout.addWidget(top_bar)

        # Right Content Stack:
        # Index 0: Overview / No Account Selected state
        # Index 1: Selected Child Account Settings (6 Tabs)
        self.right_content_stack = QStackedWidget()

        # --- Index 0: Overview / Empty or Unselected State ---
        self.page_no_selection = QWidget()
        ns_layout = QVBoxLayout(self.page_no_selection)
        ns_layout.setContentsMargins(32, 32, 32, 32)
        ns_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        ns_card = QFrame()
        ns_card.setObjectName("card_frame")
        ns_card.setMinimumWidth(560)
        ns_card.setMaximumWidth(680)
        nsc_layout = QVBoxLayout(ns_card)
        nsc_layout.setContentsMargins(32, 32, 32, 32)
        nsc_layout.setSpacing(14)
        nsc_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        ns_logo = QLabel()
        ns_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ns_pm = get_logo_pixmap(72, 72)
        if not ns_pm.isNull():
            ns_logo.setPixmap(ns_pm)
        nsc_layout.addWidget(ns_logo)

        self.lbl_ns_title = QLabel("Brak utworzonych kont użytkowników")
        self.lbl_ns_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_ns_title.setStyleSheet("font-size: 19px; font-weight: bold; color: #ffffff;")
        nsc_layout.addWidget(self.lbl_ns_title)

        self.lbl_ns_badge = QLabel("Liczba kont użytkowników w systemie: 0")
        self.lbl_ns_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_ns_badge.setStyleSheet("font-size: 13px; font-weight: bold; color: #c22e45;")
        nsc_layout.addWidget(self.lbl_ns_badge)

        self.lbl_ns_desc = QLabel(
            "Konto administratora (root / rodzic) nie posiada ograniczeń, aby zapobiec problemom z dostępem do komputera.\n\n"
            "Użyj przycisku „+ Utwórz konto dziecka” na górze lewego panelu, aby założyć konto dla dziecka."
        )
        self.lbl_ns_desc.setWordWrap(True)
        self.lbl_ns_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_ns_desc.setStyleSheet("font-size: 13px; color: #a1a1aa; line-height: 1.4;")
        nsc_layout.addWidget(self.lbl_ns_desc)

        ns_layout.addWidget(ns_card)
        self.right_content_stack.addWidget(self.page_no_selection)

        # --- Index 1: Selected Account Settings Tabs ---
        self.page_account_settings = QWidget()
        pas_layout = QVBoxLayout(self.page_account_settings)
        pas_layout.setContentsMargins(18, 14, 18, 14)

        self.tabs = QTabWidget()
        self.tab_status = self._build_tab_status()
        self.tab_time = self._build_tab_time()
        self.tab_internet = self._build_tab_internet()
        self.tab_apps = self._build_tab_apps()
        self.tab_websites = self._build_tab_websites()
        self.tab_monitor = self._build_tab_monitor()

        self.tabs.addTab(self.tab_status, "🛡️ Status i aktywność")
        self.tabs.addTab(self.tab_time, "⏱️ Limit czasu i harmonogram")
        self.tabs.addTab(self.tab_internet, "⇅ Limit internetu")
        self.tabs.addTab(self.tab_apps, "🚫 Czarna lista aplikacji")
        self.tabs.addTab(self.tab_websites, "🌐 Zablokowane strony internetowe")
        self.tabs.addTab(self.tab_monitor, "◷ Historia aktywności")
        self.tabs.currentChanged.connect(self._on_tab_changed)

        pas_layout.addWidget(self.tabs)
        self.right_content_stack.addWidget(self.page_account_settings)

        right_layout.addWidget(self.right_content_stack, 1)
        root_layout.addWidget(right_panel, 1)
        return central

    # ------------------------------------------------------------------
    # Section Header Helper
    # ------------------------------------------------------------------
    @staticmethod
    def _create_section_header(icon_txt: str, title_txt: str) -> QWidget:
        wrapper = QWidget()
        w_layout = QVBoxLayout(wrapper)
        w_layout.setContentsMargins(0, 0, 0, 2)
        w_layout.setSpacing(8)

        h_row = QHBoxLayout()
        h_row.setContentsMargins(0, 0, 0, 0)
        h_row.setSpacing(10)

        badge = QLabel(icon_txt)
        badge.setObjectName("section_icon_badge")
        badge.setFixedSize(30, 30)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h_row.addWidget(badge)

        lbl_title = QLabel(title_txt)
        lbl_title.setObjectName("section_header_title")
        lbl_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #ffffff;")
        h_row.addWidget(lbl_title, 1)

        w_layout.addLayout(h_row)

        div_line = QFrame()
        div_line.setObjectName("section_divider")
        div_line.setFixedHeight(1)
        w_layout.addWidget(div_line)
        return wrapper

    # ------------------------------------------------------------------
    # Tab 1: Status i aktywność
    # ------------------------------------------------------------------
    def _build_tab_status(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        container = QWidget()
        container.setObjectName("scroll_content")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 12, 12, 16)
        layout.setSpacing(18)

        # 1. Master Enable & Account Lock Card
        master_card = QFrame()
        master_card.setObjectName("card_frame")
        m_layout = QVBoxLayout(master_card)
        m_layout.setContentsMargins(20, 18, 20, 18)
        m_layout.setSpacing(14)

        m_layout.addWidget(self._create_section_header("🛡️", "Ochrona i dostęp do konta dziecka"))

        row_enable = QHBoxLayout()
        row_enable.setSpacing(14)
        col_en_txt = QVBoxLayout()
        lbl_en_title = QLabel("Włącz ochronę PolonOS Opiekun dla tego konta")
        lbl_en_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #ffffff;")
        lbl_en_desc = QLabel(
            "Gdy włączone, usługa systemowa w tle monitoruje czas spędzony przed ekranem, limit danych oraz blokuje zabronione aplikacje i strony WWW."
        )
        lbl_en_desc.setWordWrap(True)
        lbl_en_desc.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        col_en_txt.addWidget(lbl_en_title)
        col_en_txt.addWidget(lbl_en_desc)
        row_enable.addLayout(col_en_txt, 1)

        self.sw_enabled = ToggleSwitch()
        self.sw_enabled.clicked.connect(self._mark_unsaved)
        row_enable.addWidget(self.sw_enabled)
        m_layout.addLayout(row_enable)

        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet("background-color: #2d2d2d;")
        m_layout.addWidget(div)

        row_lock = QHBoxLayout()
        row_lock.setSpacing(14)
        col_lk_txt = QVBoxLayout()
        lbl_lk_title = QLabel("Całkowita blokada konta dziecka (Tryb kary / blokady)")
        lbl_lk_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #fca5a5;")
        lbl_lk_desc = QLabel(
            "Natychmiastowo wylogowuje dziecko i uniemożliwia ponowne zalogowanie się do czasu wyłączenia blokady przez rodzica."
        )
        lbl_lk_desc.setWordWrap(True)
        lbl_lk_desc.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        col_lk_txt.addWidget(lbl_lk_title)
        col_lk_txt.addWidget(lbl_lk_desc)
        row_lock.addLayout(col_lk_txt, 1)

        self.sw_locked = ToggleSwitch()
        self.sw_locked.clicked.connect(self._mark_unsaved)
        row_lock.addWidget(self.sw_locked)
        m_layout.addLayout(row_lock)

        layout.addWidget(master_card)

        # 2. Today's Live Activity Card
        live_card = QFrame()
        live_card.setObjectName("card_frame")
        l_layout = QVBoxLayout(live_card)
        l_layout.setContentsMargins(20, 18, 20, 18)
        l_layout.setSpacing(14)

        l_layout.addWidget(self._create_section_header("📊", "Dzisiejsza aktywność"))

        stats_grid = QGridLayout()
        stats_grid.setSpacing(14)
        stats_grid.setColumnStretch(0, 1)
        stats_grid.setColumnStretch(1, 1)

        sc1 = QFrame()
        sc1.setObjectName("stat_card")
        sc1_l = QVBoxLayout(sc1)
        sc1_l.setContentsMargins(16, 12, 16, 12)
        lbl_s1_t = QLabel("Wykorzystany czas")
        lbl_s1_t.setObjectName("stat_card_title")
        self.lbl_stat_used = QLabel("0 min")
        self.lbl_stat_used.setObjectName("stat_card_value")
        sc1_l.addWidget(lbl_s1_t)
        sc1_l.addWidget(self.lbl_stat_used)
        stats_grid.addWidget(sc1, 0, 0)

        sc2 = QFrame()
        sc2.setObjectName("stat_card")
        sc2_l = QVBoxLayout(sc2)
        sc2_l.setContentsMargins(16, 12, 16, 12)
        lbl_s2_t = QLabel("Pozostały czas na dziś")
        lbl_s2_t.setObjectName("stat_card_title")
        self.lbl_stat_remaining = QLabel("2 godz. 00 min")
        self.lbl_stat_remaining.setObjectName("stat_card_value")
        sc2_l.addWidget(lbl_s2_t)
        sc2_l.addWidget(self.lbl_stat_remaining)
        stats_grid.addWidget(sc2, 0, 1)

        l_layout.addLayout(stats_grid)

        self.usage_pbar = QProgressBar()
        self.usage_pbar.setRange(0, 100)
        self.usage_pbar.setValue(0)
        self.usage_pbar.setFixedHeight(20)
        l_layout.addWidget(self.usage_pbar)

        q_row = QHBoxLayout()
        q_row.setSpacing(8)

        lbl_adjust_today = QLabel("Zwiększ lub zmniejsz limit na dziś")
        lbl_adjust_today.setStyleSheet("color: #d4d4d8; font-size: 13px; font-weight: 600; margin-right: 4px;")
        q_row.addWidget(lbl_adjust_today)

        btn_p15 = QPushButton("+15 min")
        btn_p15.clicked.connect(lambda: self._on_bonus_time_clicked(15))
        q_row.addWidget(btn_p15)

        btn_p30 = QPushButton("+30 min")
        btn_p30.clicked.connect(lambda: self._on_bonus_time_clicked(30))
        q_row.addWidget(btn_p30)

        btn_p60 = QPushButton("+1 godz.")
        btn_p60.clicked.connect(lambda: self._on_bonus_time_clicked(60))
        q_row.addWidget(btn_p60)

        btn_m15 = QPushButton("-15 min")
        btn_m15.clicked.connect(lambda: self._on_bonus_time_clicked(-15))
        q_row.addWidget(btn_m15)

        btn_reset = QPushButton("↻ Zeruj czas dziś")
        btn_reset.clicked.connect(self._on_reset_today_clicked)
        q_row.addWidget(btn_reset)

        q_row.addStretch()

        btn_logout = QPushButton("Wyloguj dziecko teraz")
        btn_logout.setObjectName("danger_btn")
        btn_logout.clicked.connect(self._on_force_logout_clicked)
        q_row.addWidget(btn_logout)

        l_layout.addLayout(q_row)
        layout.addWidget(live_card)
        layout.addStretch()

        scroll.setWidget(container)
        return scroll

    # ------------------------------------------------------------------
    # Tab 2: Limit czasu i harmonogram
    # ------------------------------------------------------------------
    def _build_tab_time(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        container = QWidget()
        container.setObjectName("scroll_content")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 12, 12, 16)
        layout.setSpacing(18)

        # 1. Daily Time Limit Settings Card
        limit_card = QFrame()
        limit_card.setObjectName("card_frame")
        lim_layout = QVBoxLayout(limit_card)
        lim_layout.setContentsMargins(20, 18, 20, 18)
        lim_layout.setSpacing(14)

        lim_layout.addWidget(self._create_section_header("⏱️", "Ustawienia dziennego limitu czasu"))

        self.chk_time_limit_enabled = QCheckBox(
            "Aktywuj dzienny limit czasu i automatyczne wylogowanie dziecka"
        )
        self.chk_time_limit_enabled.stateChanged.connect(self._on_limit_mode_changed)
        lim_layout.addWidget(self.chk_time_limit_enabled)

        self.chk_weekend_schedule = QCheckBox(
            "Osobny limit czasu na dni szkolne (Pon–Pt) oraz weekendy (Sob–Nd)"
        )
        self.chk_weekend_schedule.stateChanged.connect(self._on_limit_mode_changed)
        lim_layout.addWidget(self.chk_weekend_schedule)

        wd_row = QHBoxLayout()
        wd_row.setSpacing(10)
        self.lbl_weekday_limit_name = QLabel("Dzienny limit czasu:")
        self.lbl_weekday_limit_name.setMinimumWidth(175)
        wd_row.addWidget(self.lbl_weekday_limit_name)

        self.slider_daily = QSlider(Qt.Orientation.Horizontal)
        self.slider_daily.setRange(15, 600)
        self.slider_daily.setSingleStep(15)
        self.slider_daily.setPageStep(30)
        self.slider_daily.valueChanged.connect(self._on_daily_slider_changed)
        wd_row.addWidget(self.slider_daily, 1)

        self.spin_daily = QSpinBox()
        self.spin_daily.setRange(5, 720)
        self.spin_daily.setSuffix(" min")
        self.spin_daily.setSingleStep(15)
        self.spin_daily.setMinimumWidth(155)
        self.spin_daily.valueChanged.connect(self._on_daily_spin_changed)
        wd_row.addWidget(self.spin_daily)

        self.lbl_daily_hm = QLabel("(2 godz. 00 min)")
        self.lbl_daily_hm.setMinimumWidth(115)
        self.lbl_daily_hm.setStyleSheet("color: #c22e45; font-weight: bold;")
        wd_row.addWidget(self.lbl_daily_hm)
        lim_layout.addLayout(wd_row)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        lbl_pr = QLabel("Szybki wybór:")
        lbl_pr.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        preset_row.addWidget(lbl_pr)
        for mins, label in [(30, "30 min"), (60, "1 godz."), (90, "1.5 godz."), (120, "2 godz."), (180, "3 godz."), (240, "4 godz."), (360, "6 godz.")]:
            b = QPushButton(label)
            b.setProperty("class", "preset_pill")
            b.clicked.connect(lambda _checked=False, m=mins: self.spin_daily.setValue(m))
            preset_row.addWidget(b)
        preset_row.addStretch()
        lim_layout.addLayout(preset_row)

        self.weekend_row_widget = QWidget()
        we_row = QHBoxLayout(self.weekend_row_widget)
        we_row.setContentsMargins(0, 4, 0, 0)
        we_row.setSpacing(10)
        lbl_we = QLabel("Limit w weekendy (Sob–Nd):")
        lbl_we.setMinimumWidth(175)
        we_row.addWidget(lbl_we)

        self.slider_weekend = QSlider(Qt.Orientation.Horizontal)
        self.slider_weekend.setRange(15, 600)
        self.slider_weekend.setSingleStep(15)
        self.slider_weekend.valueChanged.connect(self._on_weekend_slider_changed)
        we_row.addWidget(self.slider_weekend, 1)

        self.spin_weekend = QSpinBox()
        self.spin_weekend.setRange(5, 720)
        self.spin_weekend.setSuffix(" min")
        self.spin_weekend.setSingleStep(15)
        self.spin_weekend.setMinimumWidth(155)
        self.spin_weekend.valueChanged.connect(self._on_weekend_spin_changed)
        we_row.addWidget(self.spin_weekend)

        self.lbl_weekend_hm = QLabel("(3 godz. 00 min)")
        self.lbl_weekend_hm.setMinimumWidth(115)
        self.lbl_weekend_hm.setStyleSheet("color: #c22e45; font-weight: bold;")
        we_row.addWidget(self.lbl_weekend_hm)
        lim_layout.addWidget(self.weekend_row_widget)

        self.chk_notify_warnings = QCheckBox(
            "Wyświetlaj dziecku ostrzeżenia (15 min, 5 min oraz 1 min przed końcem czasu)"
        )
        self.chk_notify_warnings.stateChanged.connect(self._mark_unsaved)
        lim_layout.addWidget(self.chk_notify_warnings)

        layout.addWidget(limit_card)

        # 2. Allowed Hours / Bedtime Schedule Card
        sched_card = QFrame()
        sched_card.setObjectName("card_frame")
        sc_layout = QVBoxLayout(sched_card)
        sc_layout.setContentsMargins(20, 18, 20, 18)
        sc_layout.setSpacing(14)

        sc_layout.addWidget(self._create_section_header("◷", "Ramy czasowe i pora nocna (dozwolone godziny korzystania)"))

        self.chk_allowed_hours = QCheckBox(
            "Ogranicz korzystanie z komputera tylko do wyznaczonych godzin dnia"
        )
        self.chk_allowed_hours.stateChanged.connect(self._on_allowed_hours_toggled)
        sc_layout.addWidget(self.chk_allowed_hours)

        hours_row = QHBoxLayout()
        hours_row.setSpacing(12)
        hours_row.addWidget(QLabel("Dozwolony czas od godziny:"))

        self.time_start = QTimeEdit()
        self.time_start.setDisplayFormat("HH:mm")
        self.time_start.setTime(QTime(8, 0))
        self.time_start.setMinimumWidth(140)
        self.time_start.timeChanged.connect(self._mark_unsaved)
        hours_row.addWidget(self.time_start)

        hours_row.addWidget(QLabel("do godziny:"))
        self.time_end = QTimeEdit()
        self.time_end.setDisplayFormat("HH:mm")
        self.time_end.setTime(QTime(20, 0))
        self.time_end.setMinimumWidth(140)
        self.time_end.timeChanged.connect(self._mark_unsaved)
        hours_row.addWidget(self.time_end)

        hours_row.addStretch()
        sc_layout.addLayout(hours_row)

        lbl_sc_note = QLabel(
            "Poza wyznaczonym czasem nie można się zalogować lub konto dziecka zostanie automatycznie wylogowane"
        )
        lbl_sc_note.setWordWrap(True)
        lbl_sc_note.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        sc_layout.addWidget(lbl_sc_note)

        layout.addWidget(sched_card)
        layout.addStretch()

        scroll.setWidget(container)
        return scroll

    # ------------------------------------------------------------------
    # Tab 3: Limit internetu
    # ------------------------------------------------------------------
    def _build_tab_internet(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        container = QWidget()
        container.setObjectName("scroll_content")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 12, 12, 16)
        layout.setSpacing(18)

        data_card = QFrame()
        data_card.setObjectName("card_frame")
        dt_layout = QVBoxLayout(data_card)
        dt_layout.setContentsMargins(20, 18, 20, 18)
        dt_layout.setSpacing(14)

        dt_layout.addWidget(
            self._create_section_header("⇅", "Dzienny limit danych z internetu (pobieranie i wysyłanie)")
        )

        self.chk_data_limit_enabled = QCheckBox(
            "Aktywuj dzienny limit przesyłanych i odbieranych danych z internetu (w megabajtach)"
        )
        self.chk_data_limit_enabled.stateChanged.connect(self._on_data_limit_toggled)
        dt_layout.addWidget(self.chk_data_limit_enabled)

        dt_row = QHBoxLayout()
        dt_row.setSpacing(10)
        lbl_dt_name = QLabel("Dzienny limit danych (MB):")
        lbl_dt_name.setMinimumWidth(175)
        dt_row.addWidget(lbl_dt_name)

        self.slider_data_limit = QSlider(Qt.Orientation.Horizontal)
        self.slider_data_limit.setRange(10, 10240)
        self.slider_data_limit.setSingleStep(50)
        self.slider_data_limit.setPageStep(250)
        self.slider_data_limit.valueChanged.connect(self._on_data_slider_changed)
        dt_row.addWidget(self.slider_data_limit, 1)

        self.spin_data_limit = QSpinBox()
        self.spin_data_limit.setRange(10, 102400)
        self.spin_data_limit.setSuffix(" MB")
        self.spin_data_limit.setSingleStep(50)
        self.spin_data_limit.setMinimumWidth(165)
        self.spin_data_limit.valueChanged.connect(self._on_data_spin_changed)
        dt_row.addWidget(self.spin_data_limit)

        self.lbl_data_gb = QLabel("(1.00 GB)")
        self.lbl_data_gb.setMinimumWidth(115)
        self.lbl_data_gb.setStyleSheet("color: #c22e45; font-weight: bold;")
        dt_row.addWidget(self.lbl_data_gb)
        dt_layout.addLayout(dt_row)

        dt_preset_row = QHBoxLayout()
        dt_preset_row.setSpacing(6)
        lbl_dt_pr = QLabel("Szybki wybór:")
        lbl_dt_pr.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        dt_preset_row.addWidget(lbl_dt_pr)
        for mb_val, mb_label in [
            (10, "10 MB"),
            (100, "100 MB"),
            (250, "250 MB"),
            (500, "500 MB"),
            (1024, "1 GB"),
            (2048, "2 GB"),
            (5120, "5 GB"),
            (10240, "10 GB"),
        ]:
            b_dt = QPushButton(mb_label)
            b_dt.setProperty("class", "preset_pill")
            b_dt.clicked.connect(lambda _checked=False, m=mb_val: self.spin_data_limit.setValue(m))
            dt_preset_row.addWidget(b_dt)
        dt_preset_row.addStretch()
        dt_layout.addLayout(dt_preset_row)

        self.data_usage_pbar = QProgressBar()
        self.data_usage_pbar.setRange(0, 100)
        self.data_usage_pbar.setValue(0)
        self.data_usage_pbar.setFixedHeight(20)
        dt_layout.addWidget(self.data_usage_pbar)

        lbl_dt_note = QLabel(
            "Po przekroczeniu zaplanowanego limitu megabajtów (suma danych pobranych i wysłanych) dostęp do internetu dla konta dziecka zostanie automatycznie zablokowany do końca dnia."
        )
        lbl_dt_note.setWordWrap(True)
        lbl_dt_note.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        dt_layout.addWidget(lbl_dt_note)

        layout.addWidget(data_card)
        layout.addStretch()

        scroll.setWidget(container)
        return scroll

    # ------------------------------------------------------------------
    # Tab 4: Czarna lista aplikacji (Only shows installed presets!)
    # ------------------------------------------------------------------
    def _build_tab_apps(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(6, 10, 6, 10)
        layout.setSpacing(14)

        preset_card = QFrame()
        preset_card.setObjectName("card_frame")
        p_layout = QVBoxLayout(preset_card)
        p_layout.setContentsMargins(18, 14, 18, 14)
        p_layout.setSpacing(10)

        p_layout.addWidget(
            self._create_section_header("🚫", "Szybka blokada popularnych gier, komunikatorów i przeglądarek")
        )

        lbl_p_sub = QLabel(
            "Poniżej wyświetlane są tylko aplikacje zainstalowane w systemie. Kliknij wybrany przycisk, aby błyskawicznie dodać lub usunąć program z czarnej listy."
        )
        lbl_p_sub.setWordWrap(True)
        lbl_p_sub.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        p_layout.addWidget(lbl_p_sub)

        pills_grid = QGridLayout()
        pills_grid.setSpacing(8)
        self.preset_buttons = []

        installed_presets = get_installed_app_presets()
        for idx, (label, binaries) in enumerate(installed_presets):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("class", "preset_pill")
            btn.clicked.connect(lambda checked, bins=binaries: self._on_preset_pill_toggled(bins, checked))
            self.preset_buttons.append((btn, binaries))
            pills_grid.addWidget(btn, idx // 4, idx % 4)

        p_layout.addLayout(pills_grid)
        layout.addWidget(preset_card)

        list_card = QFrame()
        list_card.setObjectName("card_frame")
        lc_layout = QVBoxLayout(list_card)
        lc_layout.setContentsMargins(18, 14, 18, 14)
        lc_layout.setSpacing(12)

        lc_layout.addWidget(
            self._create_section_header("📋", "Czarna lista aplikacji dla wybranego konta dziecka")
        )

        add_row = QHBoxLayout()
        add_row.setSpacing(10)

        self.inp_custom_app = QLineEdit()
        self.inp_custom_app.setPlaceholderText(
            "Wpisz nazwę procesu lub pliku wykonywalnego (np. steam, vlc, cs2, telegram-desktop)..."
        )
        self.inp_custom_app.returnPressed.connect(self._on_add_custom_app)
        add_row.addWidget(self.inp_custom_app, 1)

        btn_add_custom = QPushButton("+ Dodaj do czarnej listy")
        btn_add_custom.setObjectName("primary_btn")
        btn_add_custom.clicked.connect(self._on_add_custom_app)
        add_row.addWidget(btn_add_custom)

        btn_pick_desktop = QPushButton("+ Wybierz z zainstalowanych programów...")
        btn_pick_desktop.clicked.connect(self._on_pick_installed_apps)
        add_row.addWidget(btn_pick_desktop)

        lc_layout.addLayout(add_row)

        self.table_blacklist = QTableWidget(0, 3)
        self.table_blacklist.setHorizontalHeaderLabels(["Nazwa procesu / pliku wykonywalnego", "Status ochrony", "Akcja"])
        self.table_blacklist.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_blacklist.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_blacklist.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table_blacklist.setColumnWidth(2, 130)
        self.table_blacklist.verticalHeader().setVisible(False)
        self.table_blacklist.verticalHeader().setDefaultSectionSize(46)
        self.table_blacklist.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_blacklist.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        lc_layout.addWidget(self.table_blacklist, 1)

        layout.addWidget(list_card, 1)
        return widget

    # ------------------------------------------------------------------
    # Tab 5: Zablokowane strony internetowe (Between Tab 4 and Activity Tab)
    # ------------------------------------------------------------------
    def _build_tab_websites(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        container = QWidget()
        container.setObjectName("scroll_content")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 10, 12, 14)
        layout.setSpacing(14)

        # Card 1: Blocked Websites List & Redirect Page
        sites_card = QFrame()
        sites_card.setObjectName("card_frame")
        s_layout = QVBoxLayout(sites_card)
        s_layout.setContentsMargins(18, 14, 18, 14)
        s_layout.setSpacing(10)

        s_layout.addWidget(
            self._create_section_header("🌐", "Lista zablokowanych stron internetowych i strona zastępcza")
        )

        lbl_browsers_info = QLabel(
            "🛡️ Blokada działa w przeglądarkach: Mozilla Firefox, Firefox ESR, LibreWolf, Waterfox, Floorp, "
            "Google Chrome, Chromium, Brave, Opera, Vivaldi, Microsoft Edge oraz GNOME Web (Epiphany)."
        )
        lbl_browsers_info.setWordWrap(True)
        lbl_browsers_info.setStyleSheet(
            "color: #f4f4f5; background-color: #232329; border-left: 3px solid #c22e45; "
            "border-radius: 5px; padding: 8px 12px; font-size: 13px; font-weight: 500;"
        )
        s_layout.addWidget(lbl_browsers_info)

        self.chk_web_block_enabled = QCheckBox(
            "Aktywuj blokowanie wybranych stron internetowych oraz słów kluczowych dla tego konta"
        )
        self.chk_web_block_enabled.stateChanged.connect(self._mark_unsaved)
        s_layout.addWidget(self.chk_web_block_enabled)

        redir_row = QHBoxLayout()
        redir_row.setSpacing(10)
        lbl_redir = QLabel("Strona po zablokowaniu (opcjonalnie):")
        lbl_redir.setStyleSheet("font-weight: 600; color: #d4d4d8;")
        redir_row.addWidget(lbl_redir)

        self.inp_blocked_redirect_url = QLineEdit()
        self.inp_blocked_redirect_url.setPlaceholderText(
            "Domyślnie (gdy puste): komunikat „Ta strona internetowa jest zablokowana przez Twojego rodzica” lub wpisz np. https://wikipedia.org"
        )
        self.inp_blocked_redirect_url.textChanged.connect(self._mark_unsaved)
        redir_row.addWidget(self.inp_blocked_redirect_url, 1)
        s_layout.addLayout(redir_row)

        lbl_redir_note = QLabel(
            "Jeśli dziecko wejdzie na zablokowaną stronę, pojawi się strona internetowa ustawiona powyżej przez rodzica. "
            "Jeśli pole pozostanie puste, pojawi się strona o treści: „Ta strona internetowa jest zablokowana przez Twojego rodzica”."
        )
        lbl_redir_note.setWordWrap(True)
        lbl_redir_note.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        s_layout.addWidget(lbl_redir_note)

        add_site_row = QHBoxLayout()
        add_site_row.setSpacing(10)
        self.inp_blocked_site = QLineEdit()
        self.inp_blocked_site.setPlaceholderText(
            "Wpisz adres strony internetowej do zablokowania (np. tiktok.com, youtube.com, roblox.com)..."
        )
        self.inp_blocked_site.returnPressed.connect(self._on_add_blocked_site)
        add_site_row.addWidget(self.inp_blocked_site, 1)

        btn_add_site = QPushButton("+ Dodaj adres strony")
        btn_add_site.setObjectName("primary_btn")
        btn_add_site.clicked.connect(self._on_add_blocked_site)
        add_site_row.addWidget(btn_add_site)
        s_layout.addLayout(add_site_row)

        self.table_blocked_sites = QTableWidget(0, 3)
        self.table_blocked_sites.setHorizontalHeaderLabels(["Zablokowany adres internetowy (Domena / URL)", "Status blokady", "Akcja"])
        self.table_blocked_sites.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_blocked_sites.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_blocked_sites.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table_blocked_sites.setColumnWidth(2, 125)
        self.table_blocked_sites.verticalHeader().setVisible(False)
        self.table_blocked_sites.verticalHeader().setDefaultSectionSize(44)
        self.table_blocked_sites.setMinimumHeight(165)
        self.table_blocked_sites.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_blocked_sites.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        s_layout.addWidget(self.table_blocked_sites, 1)

        layout.addWidget(sites_card, 1)

        # Card 2: Blocked Words & Expressions (Content Filter)
        kw_card = QFrame()
        kw_card.setObjectName("card_frame")
        kw_layout = QVBoxLayout(kw_card)
        kw_layout.setContentsMargins(18, 14, 18, 14)
        kw_layout.setSpacing(10)

        kw_layout.addWidget(
            self._create_section_header("🔍", "Blokowanie stron według słów i wyrażeń (filtr treści)")
        )

        lbl_kw_desc = QLabel(
            "Wpisz listę słów lub wyrażeń, które pozwolą na automatyczne zablokowanie stron internetowych zawierających "
            "określoną treść w adresie strony, wyszukiwarce, tytule lub tekście na stronie."
        )
        lbl_kw_desc.setWordWrap(True)
        lbl_kw_desc.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        kw_layout.addWidget(lbl_kw_desc)

        add_kw_row = QHBoxLayout()
        add_kw_row.setSpacing(10)
        self.inp_blocked_keyword = QLineEdit()
        self.inp_blocked_keyword.setPlaceholderText(
            "Wpisz zabronione słowo lub wyrażenie (np. hazard, kasyno, przemoc, gry online)..."
        )
        self.inp_blocked_keyword.returnPressed.connect(self._on_add_blocked_keyword)
        add_kw_row.addWidget(self.inp_blocked_keyword, 1)

        btn_add_kw = QPushButton("+ Dodaj słowo / wyrażenie")
        btn_add_kw.setObjectName("primary_btn")
        btn_add_kw.clicked.connect(self._on_add_blocked_keyword)
        add_kw_row.addWidget(btn_add_kw)
        kw_layout.addLayout(add_kw_row)

        self.table_blocked_keywords = QTableWidget(0, 3)
        self.table_blocked_keywords.setHorizontalHeaderLabels(["Zablokowane słowo lub wyrażenie", "Zakres ochrony", "Akcja"])
        self.table_blocked_keywords.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_blocked_keywords.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_blocked_keywords.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table_blocked_keywords.setColumnWidth(2, 125)
        self.table_blocked_keywords.verticalHeader().setVisible(False)
        self.table_blocked_keywords.verticalHeader().setDefaultSectionSize(44)
        self.table_blocked_keywords.setMinimumHeight(155)
        self.table_blocked_keywords.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_blocked_keywords.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        kw_layout.addWidget(self.table_blocked_keywords, 1)

        layout.addWidget(kw_card, 1)

        scroll.setWidget(container)
        return scroll

    # ------------------------------------------------------------------
    # Tab 6: Historia aktywności (Installed Programs + PDF Export + Clickable Web Links)
    # ------------------------------------------------------------------
    def _build_tab_monitor(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(6, 10, 6, 10)
        layout.setSpacing(12)

        # 1. Top Day Selector Bar (Removed deletion buttons, added PDF export)
        day_card = QFrame()
        day_card.setObjectName("card_frame")
        day_layout = QHBoxLayout(day_card)
        day_layout.setContentsMargins(16, 10, 16, 10)
        day_layout.setSpacing(10)

        lbl_day = QLabel("Wybierz dzień aktywności:")
        lbl_day.setStyleSheet("font-size: 13px; font-weight: bold; color: #ffffff;")
        day_layout.addWidget(lbl_day)

        self.combo_activity_day = QComboBox()
        self.combo_activity_day.setMinimumWidth(185)
        self.combo_activity_day.currentIndexChanged.connect(self._on_activity_day_changed)
        day_layout.addWidget(self.combo_activity_day)

        btn_ref_act = QPushButton("↻ Odśwież dzień")
        btn_ref_act.setObjectName("table_btn")
        btn_ref_act.clicked.connect(lambda: self._refresh_day_activity_ui(force_fetch=True))
        day_layout.addWidget(btn_ref_act)

        day_layout.addStretch()

        btn_pdf_full = QPushButton("📄 Generuj pełny raport PDF z dnia")
        btn_pdf_full.setObjectName("primary_btn")
        btn_pdf_full.clicked.connect(lambda: self._on_export_activity_pdf("both"))
        day_layout.addWidget(btn_pdf_full)

        layout.addWidget(day_card)

        # 2. Communicators, Browsers, Games & Installed Programs Duration Card
        apps_card = QFrame()
        apps_card.setObjectName("card_frame")
        ap_layout = QVBoxLayout(apps_card)
        ap_layout.setContentsMargins(16, 12, 16, 12)
        ap_layout.setSpacing(8)

        ap_hdr = QHBoxLayout()
        ap_hdr.setSpacing(8)
        lbl_ap_title = QLabel("Komunikatory, przeglądarki, gry i zainstalowane programy (Czas korzystania)")
        lbl_ap_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #ffffff;")
        ap_hdr.addWidget(lbl_ap_title)
        ap_hdr.addStretch()

        btn_pdf_apps = QPushButton("📄 Generuj plik PDF z historią programów")
        btn_pdf_apps.setObjectName("table_btn")
        btn_pdf_apps.clicked.connect(lambda: self._on_export_activity_pdf("apps"))
        ap_hdr.addWidget(btn_pdf_apps)
        ap_layout.addLayout(ap_hdr)

        ap_toolbar = QHBoxLayout()
        ap_toolbar.setSpacing(8)
        ap_toolbar.addWidget(QLabel("Filtruj:"))

        self.combo_app_filter = QComboBox()
        self.combo_app_filter.addItems([
            "Wszystkie (Komunikatory, przeglądarki, gry i programy)",
            "Tylko komunikatory (Discord, Messenger, WhatsApp, Telegram...)",
            "Tylko przeglądarki i gry",
            "Tylko zainstalowane programy użytkowe",
        ])
        self.combo_app_filter.currentIndexChanged.connect(self._render_day_activity_tables)
        ap_toolbar.addWidget(self.combo_app_filter)
        ap_toolbar.addStretch()

        ap_layout.addLayout(ap_toolbar)

        self.table_day_apps = QTableWidget(0, 4)
        self.table_day_apps.setHorizontalHeaderLabels([
            "Komunikator, przeglądarka, gra lub zainstalowany program",
            "Kategoria",
            "Godziny aktywności",
            "Czas korzystania",
        ])
        self.table_day_apps.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_day_apps.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_day_apps.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_day_apps.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table_day_apps.verticalHeader().setVisible(False)
        self.table_day_apps.verticalHeader().setDefaultSectionSize(42)
        self.table_day_apps.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_day_apps.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        ap_layout.addWidget(self.table_day_apps, 1)

        layout.addWidget(apps_card, 2)

        # 3. Tamper-Proof Web & Browser History Card (with PDF generation & clickable links)
        web_card = QFrame()
        web_card.setObjectName("card_frame")
        wb_layout = QVBoxLayout(web_card)
        wb_layout.setContentsMargins(16, 12, 16, 12)
        wb_layout.setSpacing(8)

        wb_hdr = QHBoxLayout()
        wb_hdr.setSpacing(8)
        lbl_wb_title = QLabel("Odwiedzone strony internetowe i podstrony (Historia dnia – kliknij adres, aby otworzyć)")
        lbl_wb_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #ffffff;")
        wb_hdr.addWidget(lbl_wb_title)
        wb_hdr.addStretch()

        btn_pdf_web = QPushButton("📄 Generuj plik PDF z historią stron WWW")
        btn_pdf_web.setObjectName("table_btn")
        btn_pdf_web.clicked.connect(lambda: self._on_export_activity_pdf("web"))
        wb_hdr.addWidget(btn_pdf_web)

        wb_layout.addLayout(wb_hdr)

        wb_filter_row = QHBoxLayout()
        wb_filter_row.setSpacing(10)

        wb_filter_row.addWidget(QLabel("Przeglądarka:"))
        self.combo_browser_filter = QComboBox()
        self.combo_browser_filter.addItems([
            "Wszystkie przeglądarki",
            "Firefox / LibreWolf / Waterfox / Floorp",
            "Google Chrome / Chromium",
            "Brave / Opera / Vivaldi / Edge",
            "GNOME Web / Falkon",
        ])
        self.combo_browser_filter.currentIndexChanged.connect(self._render_day_activity_tables)
        wb_filter_row.addWidget(self.combo_browser_filter)

        self.inp_web_search = QLineEdit()
        self.inp_web_search.setPlaceholderText("Szukaj strony, produktu lub adresu (np. allegro, youtube, tiktok, roblox)...")
        self.inp_web_search.textChanged.connect(self._render_day_activity_tables)
        wb_filter_row.addWidget(self.inp_web_search, 1)

        wb_layout.addLayout(wb_filter_row)

        self.table_day_web = QTableWidget(0, 4)
        self.table_day_web.setHorizontalHeaderLabels([
            "Godzina",
            "Przeglądarka",
            "Strona (Domena)",
            "Odwiedzona podstrona / Adres URL (Kliknij link, aby otworzyć w przeglądarce)",
        ])
        self.table_day_web.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_day_web.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_day_web.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_day_web.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table_day_web.verticalHeader().setVisible(False)
        self.table_day_web.verticalHeader().setDefaultSectionSize(44)
        self.table_day_web.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_day_web.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_day_web.cellClicked.connect(self._on_web_table_cell_clicked)
        wb_layout.addWidget(self.table_day_web, 1)

        layout.addWidget(web_card, 3)
        return widget

    # ------------------------------------------------------------------
    # Child View / Locked Screen Refresh & Mode Switching
    # ------------------------------------------------------------------
    def _refresh_child_view(self):
        my_st = self.client.get_my_status()
        uname = my_st.get("username", "uzytkownik")
        fname = my_st.get("fullname") or uname
        is_admin = bool(my_st.get("is_admin", False))

        if is_admin:
            # Parent / Administrator / root account: exact text requested by user
            self.lbl_child_topbar_sub.setText("Panel logowania administratora (Rodzica)")
            self.lbl_child_greeting.setText(f"Konto rodzica ({uname})")
            self.lbl_child_status_badge.setText(
                "✓ Konto rodzica nie podlega ograniczeniom kontroli rodzicielskiej"
            )
            self.lbl_child_status_badge.setStyleSheet("font-size: 13px; color: #10b981; font-weight: bold;")
            self.child_stats_widget.setVisible(False)
            self.lbl_sec_title.setText("Zarządzanie kontami dzieci")
            self.lbl_sec_desc.setText(
                "Zaloguj się hasłem administratora systemu. Będzie można wówczas utworzyć nowe konto dziecka lub skonfigurować limity dla istniejących już kont."
            )
            self.btn_unlock_main.setText("Zaloguj hasłem administratora systemu")
            return

        # Standard Child Account: show ONLY their own time counters
        self.lbl_child_topbar_sub.setText("Podgląd Twojego czasu korzystania z komputera (Widok chroniony)")
        self.lbl_child_greeting.setText(f"Konto użytkownika: {fname} ({uname})")
        self.child_stats_widget.setVisible(True)
        self.lbl_sec_title.setText("Zarządzanie kontami dzieci")
        self.lbl_sec_desc.setText(
            "Zaloguj się hasłem administratora systemu. Będzie można wówczas utworzyć nowe konto dziecka lub skonfigurować limity dla istniejących już kont."
        )
        self.btn_unlock_main.setText("Zaloguj hasłem administratora systemu")

        enabled = bool(my_st.get("enabled", False))
        locked = bool(my_st.get("account_locked", False))
        time_limit_on = bool(my_st.get("time_limit_enabled", True))
        used_sec = int(my_st.get("used_seconds", 0))
        eff_min = int(my_st.get("effective_limit_minutes", 120))
        rem_sec = int(my_st.get("remaining_seconds", -1))
        bonus_min = int(my_st.get("bonus_minutes", 0))

        if locked and enabled:
            self.lbl_child_status_badge.setText("⛔ Konto zostało zablokowane przez rodzica")
            self.lbl_child_status_badge.setStyleSheet("font-size: 13px; color: #f87171; font-weight: bold;")
        elif enabled:
            self.lbl_child_status_badge.setText("🛡️ Kontrola rodzicielska PolonOS Opiekun jest AKTYWNA")
            self.lbl_child_status_badge.setStyleSheet("font-size: 13px; color: #10b981; font-weight: bold;")
        else:
            self.lbl_child_status_badge.setText("ℹ️ Dla Twojego konta nie ustawiono aktywnych limitów nadzoru")
            self.lbl_child_status_badge.setStyleSheet("font-size: 13px; color: #a1a1aa; font-weight: 500;")

        self.lbl_child_used.setText(format_seconds_hm(used_sec))

        if enabled and time_limit_on and rem_sec >= 0:
            self.lbl_child_remaining.setText(format_seconds_hm(rem_sec))
            pct = min(100, int((used_sec / max(1.0, eff_min * 60.0)) * 100))
            self.child_pbar.setValue(pct)
            bonus_txt = f" (w tym bonus {bonus_min:+d} min)" if bonus_min != 0 else ""
            self.child_pbar.setFormat(
                f"Wykorzystano {used_sec // 60} min z {eff_min} min{bonus_txt} ({pct}%)"
            )
        else:
            self.lbl_child_remaining.setText("Bez limitu")
            self.child_pbar.setValue(0)
            self.child_pbar.setFormat("Brak aktywnego dziennego limitu czasu")

        if enabled and my_st.get("allowed_hours_enabled", False):
            sh = my_st.get("allowed_start", "08:00")
            eh = my_st.get("allowed_end", "20:00")
            self.lbl_child_hours.setText(f"{sh} – {eh}")
        else:
            self.lbl_child_hours.setText("Całą dobę")

        # Child Data Transfer Limit Display (Only shown if data_limit_enabled is active for this child)
        data_limit_on = bool(my_st.get("data_limit_enabled", False))
        daily_data_mb = max(1, int(my_st.get("daily_data_limit_mb", 1024)))
        used_data_mb = max(0.0, float(my_st.get("used_data_mb", 0.0)))
        data_blocked = bool(my_st.get("data_blocked", False))

        if enabled and data_limit_on:
            self.child_data_widget.setVisible(True)
            rem_mb = max(0.0, float(daily_data_mb) - used_data_mb)
            if data_blocked or rem_mb <= 0.0:
                self.lbl_child_data_remaining.setText("0.0 MB (Wyczerpano)")
                self.lbl_child_data_remaining.setStyleSheet("font-size: 20px; font-weight: bold; color: #f87171;")
            else:
                self.lbl_child_data_remaining.setText(f"{rem_mb:.1f} MB")
                self.lbl_child_data_remaining.setStyleSheet("font-size: 20px; font-weight: bold; color: #ffffff;")

            self.lbl_child_data_used.setText(f"{used_data_mb:.1f} MB z {daily_data_mb} MB")
            d_pct = min(100, int((used_data_mb / max(1.0, float(daily_data_mb))) * 100))
            self.child_data_pbar.setValue(d_pct)
            blk_suffix = " – INTERNET ZABLOKOWANY" if data_blocked else f" (Pozostało: {rem_mb:.1f} MB)"
            self.child_data_pbar.setFormat(
                f"Transfer danych: wykorzystano {used_data_mb:.1f} MB z {daily_data_mb} MB ({d_pct}%){blk_suffix}"
            )
        else:
            self.child_data_widget.setVisible(False)

    def _on_unlock_parent_panel_clicked(self):
        ok, err = self.client.unlock_admin_session()
        if ok:
            self.selected_username = None
            self.root_stack.setCurrentIndex(1)
            self.refresh_all(load_config_into_form=False)
        else:
            if err:
                QMessageBox.warning(self, "Autoryzacja Polkit", err)

    def _prompt_unsaved_changes(self, context_msg: str) -> bool:
        """
        Prompts the parent when there are unsaved changes.
        Returns True if the caller may proceed (either after saving or discarding),
        or False if the parent cancelled.
        """
        if not self._unsaved_changes:
            return True
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setWindowTitle("Niezapisane ustawienia")
        msg.setText("Masz niezapisane ustawienia w Panelu Rodzica.")
        msg.setInformativeText(context_msg)
        btn_save = msg.addButton("Zapisz ustawienia", QMessageBox.ButtonRole.AcceptRole)
        btn_discard = msg.addButton("Odrzuć zmiany", QMessageBox.ButtonRole.DestructiveRole)
        btn_cancel = msg.addButton("Anuluj", QMessageBox.ButtonRole.RejectRole)
        msg.setDefaultButton(btn_save)
        msg.exec()
        clicked = msg.clickedButton()
        if clicked == btn_save:
            if self.selected_username:
                cfg = self._collect_ui_into_config()
                ok, err = self.client.set_user_config(self.selected_username, cfg)
                if not ok:
                    QMessageBox.warning(self, "Błąd zapisu ustawień", err or "Nie udało się zapisać konfiguracji.")
                    return False
            self._unsaved_changes = False
            self._update_save_button_state()
            return True
        if clicked == btn_discard:
            self._unsaved_changes = False
            self._update_save_button_state()
            return True
        return False

    def closeEvent(self, event):
        if self.client.admin_unlocked and self._unsaved_changes:
            proceed = self._prompt_unsaved_changes(
                "Czy chcesz zapisać wprowadzone zmiany przed wyłączeniem aplikacji PolonOS Opiekun?"
            )
            if not proceed:
                event.ignore()
                return
        event.accept()

    def _on_lock_parent_panel_clicked(self):
        if self._unsaved_changes:
            if not self._prompt_unsaved_changes("Czy chcesz zapisać zmiany przed zablokowaniem Panelu Rodzica?"):
                return
        self._unsaved_changes = False
        self._update_save_button_state()
        self.selected_username = None
        self.client.lock_admin_session()
        self.snapshot = {"users": [], "logs": [], "daemon_running": False}
        self.root_stack.setCurrentIndex(0)
        self._refresh_child_view()

    # ------------------------------------------------------------------
    # State Synchronization & Form Population (Parent Panel)
    # ------------------------------------------------------------------
    def refresh_all(self, load_config_into_form: bool = False):
        if not self.client.admin_unlocked:
            self.root_stack.setCurrentIndex(0)
            self._refresh_child_view()
            return

        self.snapshot = self.client.get_state_snapshot()
        if not self.client.admin_unlocked:
            self.root_stack.setCurrentIndex(0)
            self._refresh_child_view()
            return

        daemon_ok = bool(self.snapshot.get("daemon_running", False))

        if daemon_ok:
            self.lbl_daemon_status.setText("● Usługa: Aktywna (systemd)")
            self.lbl_daemon_status.setStyleSheet("font-size: 12px; font-weight: bold; color: #10b981;")
            self.btn_start_daemon.setVisible(False)
        else:
            self.lbl_daemon_status.setText("● Usługa: Zatrzymana")
            self.lbl_daemon_status.setStyleSheet("font-size: 12px; font-weight: bold; color: #f59e0b;")
            self.btn_start_daemon.setVisible(True)

        users = self.snapshot.get("users", [])
        self.lbl_acc_sec.setText(f"KONTA UŻYTKOWNIKÓW ({len(users)})")

        if self.selected_username and not any(u["username"] == self.selected_username for u in users):
            self.selected_username = None

        self._rebuild_sidebar_users(users)
        self._update_right_panel_view(users, load_config_into_form=load_config_into_form)

        if self.selected_username and (load_config_into_form or self.tabs.currentWidget() == self.tab_monitor):
            self._refresh_day_activity_ui(force_fetch=load_config_into_form)

    def _on_periodic_refresh(self):
        if self.root_stack.currentIndex() == 0 or not self.client.admin_unlocked:
            self._refresh_child_view()
        else:
            self.refresh_all(load_config_into_form=not self._unsaved_changes)

    def _rebuild_sidebar_users(self, users: list):
        while self.users_list_layout.count() > 1:
            item = self.users_list_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        for u in users:
            is_sel = (u["username"] == self.selected_username)
            card = UserAccountCard(u, selected=is_sel)
            card.clicked.connect(self._on_user_selected)
            self.users_list_layout.insertWidget(self.users_list_layout.count() - 1, card)

    def _update_right_panel_view(self, users: list, load_config_into_form: bool = False):
        count = len(users)
        u = self._get_selected_user_dict()

        if u is None:
            self.right_content_stack.setCurrentIndex(0)
            self.btn_save_config.setVisible(False)
            self.lbl_selected_user_title.setText("Panel Sterowania Rodzica")

            if count == 0:
                self.lbl_selected_user_sub.setText("Brak utworzonych kont innych użytkowników w systemie")
                self.lbl_ns_title.setText("Brak innych kont użytkowników w systemie")
                self.lbl_ns_badge.setText("Wykryto kont użytkowników: 0")
                self.lbl_ns_desc.setText(
                    "W systemie PolonOS nie ma obecnie żadnych dodatkowych kont użytkowników (dzieci). "
                    "Konto administratora (root / rodzic) nie posiada ustawień ograniczeń.\n\n"
                    "Kliknij przycisk „+ Utwórz konto dziecka” na górze lewego panelu, aby założyć nowe konto."
                )
            else:
                self.lbl_selected_user_sub.setText(
                    f"Wykryto kont użytkowników: {count} – wybierz konto z panelu po lewej stronie"
                )
                self.lbl_ns_title.setText("Wybierz konto użytkownika z lewego panelu")
                self.lbl_ns_badge.setText(f"Wykryto kont innych użytkowników: {count}")
                self.lbl_ns_desc.setText(
                    "Kliknij wybrane konto użytkownika na liście po lewej stronie, "
                    "aby otworzyć na głównym ekranie jego ustawienia limitów czasu, "
                    "harmonogramu, blokady stron WWW oraz czarnej listy aplikacji."
                )
            return

        self.right_content_stack.setCurrentIndex(1)
        self.btn_save_config.setVisible(True)
        self._update_live_stats_for_selected_user()
        if load_config_into_form:
            self._load_selected_user_config_into_ui()

    def _get_selected_user_dict(self) -> dict | None:
        if not self.selected_username:
            return None
        for u in self.snapshot.get("users", []):
            if u["username"] == self.selected_username:
                return u
        return None

    def _on_user_selected(self, username: str):
        if username == self.selected_username:
            return
        if self._unsaved_changes:
            if not self._prompt_unsaved_changes(
                f"Czy chcesz zapisać zmiany dla konta '{self.selected_username}' przed przełączeniem na inne konto?"
            ):
                return
        self.selected_username = username
        self._unsaved_changes = False
        self._update_save_button_state()
        self.refresh_all(load_config_into_form=True)

    def _update_live_stats_for_selected_user(self):
        u = self._get_selected_user_dict()
        if not u:
            return

        fname = u.get("fullname") or u["username"]
        uname = u["username"]
        self.lbl_selected_user_title.setText(f"Ustawienia konta: {fname} ({uname})")

        is_online = u.get("is_online", False)
        cfg = u.get("config", {})
        enabled = cfg.get("enabled", False)
        status_str = "● Zalogowany w systemie" if is_online else "● Wylogowany"
        prot_str = "Ochrona WŁĄCZONA" if enabled else "Ochrona wyłączona"
        self.lbl_selected_user_sub.setText(f"{status_str}   •   {prot_str}   •   UID: {u.get('uid')}")

        used_sec = int(u.get("used_seconds", 0))
        eff_min = int(u.get("effective_limit_minutes", 120))
        rem_sec = int(u.get("remaining_seconds", -1))
        bonus_min = int(u.get("bonus_minutes", 0))

        self.lbl_stat_used.setText(format_seconds_hm(used_sec))

        if not enabled or not cfg.get("time_limit_enabled", True):
            self.lbl_stat_remaining.setText("Bez limitu")
            self.usage_pbar.setValue(0)
            self.usage_pbar.setFormat("Brak aktywnego limitu dziennego")
        else:
            self.lbl_stat_remaining.setText(format_seconds_hm(rem_sec))
            pct = min(100, int((used_sec / max(1.0, eff_min * 60.0)) * 100))
            self.usage_pbar.setValue(pct)
            bonus_txt = f" (w tym bonus {bonus_min:+d} min)" if bonus_min != 0 else ""
            self.usage_pbar.setFormat(
                f"Wykorzystano {used_sec // 60} min z {eff_min} min{bonus_txt} ({pct}%)"
            )

        used_mb = float(u.get("used_data_mb", 0.0))
        lim_mb = max(1, int(cfg.get("daily_data_limit_mb", u.get("daily_data_limit_mb", 1024))))
        data_lim_on = bool(cfg.get("data_limit_enabled", u.get("data_limit_enabled", False)))
        data_blocked = bool(u.get("data_blocked", False))

        if not enabled or not data_lim_on:
            self.data_usage_pbar.setValue(0)
            self.data_usage_pbar.setFormat(
                f"Zużyto dzisiaj: {used_mb:.1f} MB (Brak aktywnego limitu danych)"
            )
        else:
            d_pct = min(100, int((used_mb / max(1.0, float(lim_mb))) * 100))
            self.data_usage_pbar.setValue(d_pct)
            blk_str = " – INTERNET ZABLOKOWANY" if data_blocked else ""
            self.data_usage_pbar.setFormat(
                f"Zużyto dzisiaj: {used_mb:.1f} MB z {lim_mb} MB ({d_pct}%){blk_str}"
            )

    def _load_selected_user_config_into_ui(self):
        u = self._get_selected_user_dict()
        if not u:
            return

        self._loading_ui = True
        cfg = dict(u.get("config", {}))
        self.current_working_config = cfg
        self.current_working_config["blocked_apps"] = list(cfg.get("blocked_apps", []))
        self.current_working_config["blocked_sites"] = list(cfg.get("blocked_sites", []))
        self.current_working_config["blocked_keywords"] = list(cfg.get("blocked_keywords", []))

        self.sw_enabled.setChecked(bool(cfg.get("enabled", False)))
        self.sw_locked.setChecked(bool(cfg.get("account_locked", False)))
        self.chk_time_limit_enabled.setChecked(bool(cfg.get("time_limit_enabled", True)))
        self.chk_weekend_schedule.setChecked(bool(cfg.get("use_weekend_schedule", False)))

        use_we = bool(cfg.get("use_weekend_schedule", False))
        daily_val = int(cfg.get("weekday_limit_minutes" if use_we else "daily_limit_minutes", 120))
        we_val = int(cfg.get("weekend_limit_minutes", 180))

        self.spin_daily.setValue(daily_val)
        self.slider_daily.setValue(min(600, max(15, daily_val)))
        self._update_hm_label(self.lbl_daily_hm, daily_val)

        self.spin_weekend.setValue(we_val)
        self.slider_weekend.setValue(min(600, max(15, we_val)))
        self._update_hm_label(self.lbl_weekend_hm, we_val)

        self.weekend_row_widget.setVisible(use_we)
        self.lbl_weekday_limit_name.setText(
            "Limit w dni nauki (Pon–Pt):" if use_we else "Dzienny limit czasu:"
        )

        self.chk_notify_warnings.setChecked(bool(cfg.get("notify_warnings", True)))
        self.chk_allowed_hours.setChecked(bool(cfg.get("allowed_hours_enabled", False)))

        try:
            sh, sm = [int(x) for x in str(cfg.get("allowed_start", "08:00")).split(":", 1)]
            self.time_start.setTime(QTime(sh, sm))
        except Exception:
            self.time_start.setTime(QTime(8, 0))

        try:
            eh, em = [int(x) for x in str(cfg.get("allowed_end", "20:00")).split(":", 1)]
            self.time_end.setTime(QTime(eh, em))
        except Exception:
            self.time_end.setTime(QTime(20, 0))

        self.time_start.setEnabled(self.chk_allowed_hours.isChecked())
        self.time_end.setEnabled(self.chk_allowed_hours.isChecked())

        data_lim_on = bool(cfg.get("data_limit_enabled", False))
        data_lim_mb = int(cfg.get("daily_data_limit_mb", 1024))
        self.chk_data_limit_enabled.setChecked(data_lim_on)
        self.spin_data_limit.setValue(data_lim_mb)
        self.slider_data_limit.setValue(min(10240, max(10, data_lim_mb)))
        self._update_data_gb_label(self.lbl_data_gb, data_lim_mb)
        self.slider_data_limit.setEnabled(data_lim_on)
        self.spin_data_limit.setEnabled(data_lim_on)

        self.chk_web_block_enabled.setChecked(bool(cfg.get("web_block_enabled", True)))
        self.inp_blocked_redirect_url.setText(str(cfg.get("blocked_redirect_url", "") or ""))

        self._refresh_blacklist_ui()
        self._refresh_websites_ui()
        self._loading_ui = False
        self._unsaved_changes = False
        self._update_save_button_state()

    def _collect_ui_into_config(self) -> dict:
        if not self.current_working_config:
            self.current_working_config = {}
        use_we = self.chk_weekend_schedule.isChecked()
        daily_val = int(self.spin_daily.value())
        we_val = int(self.spin_weekend.value())
        data_mb_val = int(self.spin_data_limit.value())

        cfg = {
            "enabled": bool(self.sw_enabled.isChecked()),
            "account_locked": bool(self.sw_locked.isChecked()),
            "time_limit_enabled": bool(self.chk_time_limit_enabled.isChecked()),
            "use_weekend_schedule": use_we,
            "daily_limit_minutes": daily_val,
            "weekday_limit_minutes": daily_val,
            "weekend_limit_minutes": we_val,
            "notify_warnings": bool(self.chk_notify_warnings.isChecked()),
            "allowed_hours_enabled": bool(self.chk_allowed_hours.isChecked()),
            "allowed_start": self.time_start.time().toString("HH:mm"),
            "allowed_end": self.time_end.time().toString("HH:mm"),
            "data_limit_enabled": bool(self.chk_data_limit_enabled.isChecked()),
            "daily_data_limit_mb": data_mb_val,
            "blocked_apps": sorted(
                list({x.strip().lower() for x in self.current_working_config.get("blocked_apps", []) if x.strip()})
            ),
            "web_block_enabled": bool(self.chk_web_block_enabled.isChecked()),
            "blocked_redirect_url": self.inp_blocked_redirect_url.text().strip(),
            "blocked_sites": sorted(
                list({x.strip().lower() for x in self.current_working_config.get("blocked_sites", []) if x.strip()})
            ),
            "blocked_keywords": [
                x.strip() for x in self.current_working_config.get("blocked_keywords", []) if x.strip()
            ],
        }
        return cfg

    # ------------------------------------------------------------------
    # UI Event Handlers & Form Helpers
    # ------------------------------------------------------------------
    def _update_save_button_state(self):
        """
        Updates the top 'Zapisz ustawienia' button:
        - When all settings are saved: gray and disabled (inactive).
        - When settings are modified: red, active, and gently blinking/pulsing.
        """
        if not hasattr(self, "btn_save_config"):
            return
        if not self._unsaved_changes:
            self.save_blink_timer.stop()
            self._blink_phase = False
            self.btn_save_config.setEnabled(False)
            self.btn_save_config.setText("✓ Zapisz ustawienia")
            self.btn_save_config.setStyleSheet(
                "QPushButton { background-color: #27272a; color: #71717a; border: 1px solid #3f3f46; "
                "border-radius: 6px; padding: 8px 16px; font-weight: 600; }"
            )
        else:
            self.btn_save_config.setEnabled(True)
            self.btn_save_config.setText("● Zapisz ustawienia *")
            if not self.save_blink_timer.isActive():
                self._blink_phase = True
                self.save_blink_timer.start()
            self._apply_unsaved_blink_style()

    def _apply_unsaved_blink_style(self):
        if self._blink_phase:
            self.btn_save_config.setStyleSheet(
                "QPushButton { background-color: #e11d48; color: #ffffff; border: 2px solid #fda4af; "
                "border-radius: 6px; padding: 7px 15px; font-weight: bold; } "
                "QPushButton:hover { background-color: #f43f5e; }"
            )
        else:
            self.btn_save_config.setStyleSheet(
                "QPushButton { background-color: #b91c1c; color: #ffe4e6; border: 1px solid #f43f5e; "
                "border-radius: 6px; padding: 8px 16px; font-weight: bold; } "
                "QPushButton:hover { background-color: #dc2626; }"
            )

    def _on_save_button_blink_tick(self):
        if not self._unsaved_changes:
            self._update_save_button_state()
            return
        self._blink_phase = not self._blink_phase
        self._apply_unsaved_blink_style()

    def _mark_unsaved(self, *args):
        if self._loading_ui:
            return
        self._unsaved_changes = True
        self._update_save_button_state()

    @staticmethod
    def _update_hm_label(label: QLabel, minutes: int):
        h = minutes // 60
        m = minutes % 60
        label.setText(f"({h} godz. {m:02d} min)")

    @staticmethod
    def _update_data_gb_label(label: QLabel, mb: int):
        if mb >= 1024:
            gb = mb / 1024.0
            label.setText(f"({gb:.2f} GB)")
        else:
            label.setText(f"({mb} MB)")

    def _on_daily_slider_changed(self, val: int):
        if self.spin_daily.value() != val:
            self.spin_daily.setValue(val)
        self._update_hm_label(self.lbl_daily_hm, val)
        self._mark_unsaved()

    def _on_daily_spin_changed(self, val: int):
        if 15 <= val <= 600 and self.slider_daily.value() != val:
            self.slider_daily.blockSignals(True)
            self.slider_daily.setValue(val)
            self.slider_daily.blockSignals(False)
        self._update_hm_label(self.lbl_daily_hm, val)
        self._mark_unsaved()

    def _on_weekend_slider_changed(self, val: int):
        if self.spin_weekend.value() != val:
            self.spin_weekend.setValue(val)
        self._update_hm_label(self.lbl_weekend_hm, val)
        self._mark_unsaved()

    def _on_weekend_spin_changed(self, val: int):
        if 15 <= val <= 600 and self.slider_weekend.value() != val:
            self.slider_weekend.blockSignals(True)
            self.slider_weekend.setValue(val)
            self.slider_weekend.blockSignals(False)
        self._update_hm_label(self.lbl_weekend_hm, val)
        self._mark_unsaved()

    def _on_data_slider_changed(self, val: int):
        if self.spin_data_limit.value() != val:
            self.spin_data_limit.setValue(val)
        self._update_data_gb_label(self.lbl_data_gb, val)
        self._mark_unsaved()

    def _on_data_spin_changed(self, val: int):
        if 10 <= val <= 10240 and self.slider_data_limit.value() != val:
            self.slider_data_limit.blockSignals(True)
            self.slider_data_limit.setValue(val)
            self.slider_data_limit.blockSignals(False)
        self._update_data_gb_label(self.lbl_data_gb, val)
        self._mark_unsaved()

    def _on_data_limit_toggled(self):
        en = self.chk_data_limit_enabled.isChecked()
        self.slider_data_limit.setEnabled(en)
        self.spin_data_limit.setEnabled(en)
        self._mark_unsaved()

    def _on_limit_mode_changed(self):
        use_we = self.chk_weekend_schedule.isChecked()
        self.weekend_row_widget.setVisible(use_we)
        self.lbl_weekday_limit_name.setText(
            "Limit w dni nauki (Pon–Pt):" if use_we else "Dzienny limit czasu:"
        )
        self._mark_unsaved()

    def _on_allowed_hours_toggled(self):
        en = self.chk_allowed_hours.isChecked()
        self.time_start.setEnabled(en)
        self.time_end.setEnabled(en)
        self._mark_unsaved()

    # ------------------------------------------------------------------
    # Blacklist Management UI (Tab 4)
    # ------------------------------------------------------------------
    def _refresh_blacklist_ui(self):
        if not self.current_working_config:
            return
        apps = sorted(
            list({x.strip().lower() for x in self.current_working_config.get("blocked_apps", []) if x.strip()})
        )
        self.current_working_config["blocked_apps"] = apps
        apps_set = set(apps)

        for btn, bins in self.preset_buttons:
            btn.blockSignals(True)
            btn.setChecked(all(b.lower() in apps_set for b in bins))
            btn.blockSignals(False)

        self.table_blacklist.setRowCount(len(apps))
        for row, app_name in enumerate(apps):
            self.table_blacklist.setRowHeight(row, 46)

            it_name = QTableWidgetItem(app_name)
            it_name.setForeground(QColor("#ffffff"))
            font_b = QFont()
            font_b.setBold(True)
            it_name.setFont(font_b)
            self.table_blacklist.setItem(row, 0, it_name)

            it_status = QTableWidgetItem("🚫 Zablokowany")
            it_status.setForeground(QColor("#fca5a5"))
            self.table_blacklist.setItem(row, 1, it_status)

            cell_w = QWidget()
            cell_l = QHBoxLayout(cell_w)
            cell_l.setContentsMargins(8, 6, 8, 6)
            cell_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            btn_rm = QPushButton("Usuń")
            btn_rm.setObjectName("table_btn_danger")
            btn_rm.setFixedHeight(28)
            btn_rm.setMinimumWidth(86)
            btn_rm.clicked.connect(lambda _c=False, a=app_name: self._remove_app_from_blacklist(a))
            cell_l.addWidget(btn_rm)
            self.table_blacklist.setCellWidget(row, 2, cell_w)

    def _save_config_silently(self):
        if not self.selected_username:
            return
        cfg = self._collect_ui_into_config()
        ok, _err = self.client.set_user_config(self.selected_username, cfg)
        if ok:
            self._unsaved_changes = False
            self._update_save_button_state()

    def _on_preset_pill_toggled(self, binaries: list, checked: bool):
        if not self.current_working_config:
            return
        apps = set(self.current_working_config.get("blocked_apps", []))
        if checked:
            for b in binaries:
                apps.add(b.lower())
            self.sw_enabled.setChecked(True)
        else:
            for b in binaries:
                apps.discard(b.lower())
        self.current_working_config["blocked_apps"] = sorted(list(apps))
        self._refresh_blacklist_ui()
        self._mark_unsaved()

    def _on_add_custom_app(self):
        if not self.current_working_config:
            return
        raw = self.inp_custom_app.text().strip().lower()
        if not raw:
            return
        app_name = os.path.basename(raw.split()[0])
        if not app_name:
            return
        apps = set(self.current_working_config.get("blocked_apps", []))
        apps.add(app_name)
        self.current_working_config["blocked_apps"] = sorted(list(apps))
        self.inp_custom_app.clear()
        self.sw_enabled.setChecked(True)
        self._refresh_blacklist_ui()
        self._mark_unsaved()

    def _remove_app_from_blacklist(self, app_name: str):
        if not self.current_working_config:
            return
        apps = set(self.current_working_config.get("blocked_apps", []))
        apps.discard(app_name.lower())
        self.current_working_config["blocked_apps"] = sorted(list(apps))
        self._refresh_blacklist_ui()
        self._mark_unsaved()

    def _on_pick_installed_apps(self):
        if not self.current_working_config:
            return
        installed = get_installed_desktop_apps()
        existing = self.current_working_config.get("blocked_apps", [])
        dlg = DesktopAppPickerDialog(installed, existing, self)
        if dlg.exec():
            apps = set(existing)
            for b in dlg.selected_binaries:
                apps.add(b.lower())
            self.current_working_config["blocked_apps"] = sorted(list(apps))
            if apps:
                self.sw_enabled.setChecked(True)
            self._refresh_blacklist_ui()
            self._mark_unsaved()

    # ------------------------------------------------------------------
    # Blocked Websites & Keywords Management UI (Tab 5)
    # ------------------------------------------------------------------
    def _refresh_websites_ui(self):
        if not self.current_working_config:
            return
        sites = sorted(
            list({x.strip().lower() for x in self.current_working_config.get("blocked_sites", []) if x.strip()})
        )
        self.current_working_config["blocked_sites"] = sites

        keywords = []
        seen_kw = set()
        for k in self.current_working_config.get("blocked_keywords", []):
            ks = str(k).strip()
            if ks and ks.lower() not in seen_kw:
                seen_kw.add(ks.lower())
                keywords.append(ks)
        self.current_working_config["blocked_keywords"] = keywords

        font_b = QFont()
        font_b.setBold(True)

        # Populate Blocked Sites Table
        self.table_blocked_sites.setRowCount(len(sites))
        for row, site in enumerate(sites):
            self.table_blocked_sites.setRowHeight(row, 44)
            it_site = QTableWidgetItem(f"🌐 {site}")
            it_site.setForeground(QColor("#ffffff"))
            it_site.setFont(font_b)
            self.table_blocked_sites.setItem(row, 0, it_site)

            it_st = QTableWidgetItem("🚫 Zablokowana domena / adres")
            it_st.setForeground(QColor("#fca5a5"))
            self.table_blocked_sites.setItem(row, 1, it_st)

            cell_w = QWidget()
            cell_l = QHBoxLayout(cell_w)
            cell_l.setContentsMargins(6, 5, 6, 5)
            cell_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            btn_rm = QPushButton("Usuń")
            btn_rm.setObjectName("table_btn_danger")
            btn_rm.setFixedHeight(28)
            btn_rm.setMinimumWidth(82)
            btn_rm.clicked.connect(lambda _c=False, s=site: self._remove_blocked_site(s))
            cell_l.addWidget(btn_rm)
            self.table_blocked_sites.setCellWidget(row, 2, cell_w)

        # Populate Blocked Keywords Table
        self.table_blocked_keywords.setRowCount(len(keywords))
        for row, kw in enumerate(keywords):
            self.table_blocked_keywords.setRowHeight(row, 44)
            it_kw = QTableWidgetItem(f"🔍 „{kw}”")
            it_kw.setForeground(QColor("#ffffff"))
            it_kw.setFont(font_b)
            self.table_blocked_keywords.setItem(row, 0, it_kw)

            it_scope = QTableWidgetItem("🚫 Treść strony, tytuł i adres URL")
            it_scope.setForeground(QColor("#fbbf24"))
            self.table_blocked_keywords.setItem(row, 1, it_scope)

            cell_w = QWidget()
            cell_l = QHBoxLayout(cell_w)
            cell_l.setContentsMargins(6, 5, 6, 5)
            cell_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            btn_rm = QPushButton("Usuń")
            btn_rm.setObjectName("table_btn_danger")
            btn_rm.setFixedHeight(28)
            btn_rm.setMinimumWidth(82)
            btn_rm.clicked.connect(lambda _c=False, k=kw: self._remove_blocked_keyword(k))
            cell_l.addWidget(btn_rm)
            self.table_blocked_keywords.setCellWidget(row, 2, cell_w)

    def _on_add_blocked_site(self):
        if not self.current_working_config:
            return
        raw = self.inp_blocked_site.text().strip().lower()
        if not raw:
            return
        for prefix in ("https://", "http://"):
            if raw.startswith(prefix):
                raw = raw[len(prefix):]
        raw = raw.rstrip("/")
        if raw.startswith("www.") and raw.count(".") >= 2:
            raw = raw[4:]
        if not raw:
            return
        sites = set(self.current_working_config.get("blocked_sites", []))
        sites.add(raw)
        self.current_working_config["blocked_sites"] = sorted(list(sites))
        self.inp_blocked_site.clear()
        self.sw_enabled.setChecked(True)
        self.chk_web_block_enabled.setChecked(True)
        self._refresh_websites_ui()
        self._mark_unsaved()

    def _remove_blocked_site(self, site: str):
        if not self.current_working_config:
            return
        sites = set(self.current_working_config.get("blocked_sites", []))
        sites.discard(site.lower())
        self.current_working_config["blocked_sites"] = sorted(list(sites))
        self._refresh_websites_ui()
        self._mark_unsaved()

    def _on_add_blocked_keyword(self):
        if not self.current_working_config:
            return
        raw = self.inp_blocked_keyword.text().strip()
        if not raw:
            return
        kws = list(self.current_working_config.get("blocked_keywords", []))
        if not any(k.lower() == raw.lower() for k in kws):
            kws.append(raw)
        self.current_working_config["blocked_keywords"] = kws
        self.inp_blocked_keyword.clear()
        self.sw_enabled.setChecked(True)
        self.chk_web_block_enabled.setChecked(True)
        self._refresh_websites_ui()
        self._mark_unsaved()

    def _remove_blocked_keyword(self, keyword: str):
        if not self.current_working_config:
            return
        kws = [
            k for k in self.current_working_config.get("blocked_keywords", [])
            if k.lower() != keyword.lower()
        ]
        self.current_working_config["blocked_keywords"] = kws
        self._refresh_websites_ui()
        self._mark_unsaved()

    # ------------------------------------------------------------------
    # Daily Activity, Installed Programs, Clickable Links & PDF Export (Tab 6)
    # ------------------------------------------------------------------
    def _on_tab_changed(self, idx: int):
        if self.tabs.widget(idx) == self.tab_monitor and self.selected_username:
            self._refresh_day_activity_ui(force_fetch=True)

    def _get_selected_activity_day(self) -> str:
        raw = self.combo_activity_day.currentData()
        if raw:
            return str(raw)
        return datetime.now().strftime("%Y-%m-%d")

    def _on_activity_day_changed(self, _idx: int):
        if self._loading_ui or not self.selected_username:
            return
        self._refresh_day_activity_ui(force_fetch=True)

    def _refresh_day_activity_ui(self, force_fetch: bool = False):
        if not self.selected_username:
            self.table_day_apps.setRowCount(0)
            self.table_day_web.setRowCount(0)
            return

        day_str = self._get_selected_activity_day()
        act = self.client.get_user_day_activity(self.selected_username, day_str)
        self.current_activity_data = act

        avail_days = act.get("available_days", [])
        today = datetime.now().strftime("%Y-%m-%d")
        if not avail_days:
            avail_days = [today]

        self._loading_ui = True
        self.combo_activity_day.blockSignals(True)
        prev_day = day_str if day_str in avail_days else avail_days[0]
        self.combo_activity_day.clear()
        for d in avail_days:
            lbl = f"{d} (Dzisiaj)" if d == today else d
            self.combo_activity_day.addItem(lbl, d)
        idx = self.combo_activity_day.findData(prev_day)
        if idx >= 0:
            self.combo_activity_day.setCurrentIndex(idx)
        self.combo_activity_day.blockSignals(False)
        self._loading_ui = False

        self._render_day_activity_tables()

    def _get_filtered_activity_lists(self) -> tuple[list, list]:
        apps_all = self.current_activity_data.get("apps", [])
        f_idx = self.combo_app_filter.currentIndex()
        if f_idx == 1:
            apps_filtered = [a for a in apps_all if a.get("category") == "Komunikator"]
        elif f_idx == 2:
            apps_filtered = [a for a in apps_all if a.get("category") in ("Przeglądarka", "Gra / Rozrywka")]
        elif f_idx == 3:
            apps_filtered = [a for a in apps_all if a.get("category") == "Program"]
        else:
            apps_filtered = list(apps_all)

        web_all = self.current_activity_data.get("web", [])
        b_filter_idx = self.combo_browser_filter.currentIndex()
        q_text = self.inp_web_search.text().strip().lower()

        web_filtered = []
        for w in web_all:
            browser = (w.get("browser") or "").lower()
            domain = (w.get("domain") or "").lower()
            url = (w.get("url") or "").lower()
            title = (w.get("title") or "").lower()

            if b_filter_idx == 1 and not any(k in browser for k in ("firefox", "librewolf", "waterfox", "floorp")):
                continue
            elif b_filter_idx == 2 and not any(k in browser for k in ("chrome", "chromium")):
                continue
            elif b_filter_idx == 3 and not any(k in browser for k in ("brave", "opera", "vivaldi", "edge")):
                continue
            elif b_filter_idx == 4 and not any(k in browser for k in ("gnome", "epiphany", "falkon")):
                continue

            if q_text and (q_text not in domain and q_text not in url and q_text not in title and q_text not in browser):
                continue
            web_filtered.append(w)

        return apps_filtered, web_filtered

    def _render_day_activity_tables(self, *_args):
        apps_filtered, web_filtered = self._get_filtered_activity_lists()
        f_bold = QFont()
        f_bold.setBold(True)

        self.table_day_apps.setRowCount(len(apps_filtered))
        for row, a in enumerate(apps_filtered):
            self.table_day_apps.setRowHeight(row, 42)
            name = a.get("name", "")
            cat = a.get("category", "Program")
            dur_sec = int(a.get("duration_seconds", 0))
            first_s = a.get("first_seen", "")
            last_s = a.get("last_seen", "")

            if cat == "Komunikator":
                icon_prefix = "✉ "
            elif cat == "Przeglądarka":
                icon_prefix = "🌐 "
            elif "Gra" in cat:
                icon_prefix = "🎮 "
            else:
                icon_prefix = "💻 "

            it_name = QTableWidgetItem(f"{icon_prefix}{name}")
            it_name.setForeground(QColor("#ffffff"))
            it_name.setFont(f_bold)
            self.table_day_apps.setItem(row, 0, it_name)

            it_cat = QTableWidgetItem(cat)
            if cat == "Komunikator":
                it_cat.setForeground(QColor("#f43f5e"))
                it_cat.setFont(f_bold)
            elif cat == "Przeglądarka":
                it_cat.setForeground(QColor("#60a5fa"))
            elif "Gra" in cat:
                it_cat.setForeground(QColor("#fbbf24"))
            else:
                it_cat.setForeground(QColor("#a78bfa"))
            self.table_day_apps.setItem(row, 1, it_cat)

            hours_txt = f"{first_s} – {last_s}" if (first_s and last_s and first_s != last_s) else (first_s or "—")
            self.table_day_apps.setItem(row, 2, QTableWidgetItem(hours_txt))

            it_dur = QTableWidgetItem(format_seconds_hm(dur_sec))
            it_dur.setForeground(QColor("#10b981") if dur_sec > 0 else QColor("#a1a1aa"))
            it_dur.setFont(f_bold)
            self.table_day_apps.setItem(row, 3, it_dur)

        # Render Web History Table with clickable links
        self.table_day_web.setRowCount(len(web_filtered))
        for row, w in enumerate(web_filtered):
            self.table_day_web.setRowHeight(row, 44)
            t_str = w.get("time", "")
            browser_lbl = w.get("browser", "")
            domain_lbl = w.get("domain", "")
            title_lbl = w.get("title", "")
            url_lbl = w.get("url", "")

            it_time = QTableWidgetItem(t_str)
            self.table_day_web.setItem(row, 0, it_time)

            it_br = QTableWidgetItem(browser_lbl)
            it_br.setForeground(QColor("#60a5fa"))
            self.table_day_web.setItem(row, 1, it_br)

            it_dom = QTableWidgetItem(domain_lbl)
            it_dom.setForeground(QColor("#ffffff"))
            it_dom.setFont(f_bold)
            it_dom.setData(Qt.ItemDataRole.UserRole, url_lbl)
            self.table_day_web.setItem(row, 2, it_dom)

            # Clickable link widget in column 3
            it_url_backing = QTableWidgetItem("")
            it_url_backing.setData(Qt.ItemDataRole.UserRole, url_lbl)
            it_url_backing.setToolTip(f"Kliknij, aby otworzyć w przeglądarce:\n{url_lbl}")
            self.table_day_web.setItem(row, 3, it_url_backing)

            safe_url = html.escape(url_lbl, quote=True)
            safe_title = html.escape(title_lbl) if (title_lbl and title_lbl != domain_lbl) else ""
            if safe_title:
                link_html = (
                    f"<span style='color:#e4e4e7; font-weight:600;'>{safe_title}</span> — "
                    f"<a href='{safe_url}' style='color:#60a5fa; text-decoration:underline;'>{safe_url}</a>"
                )
            else:
                link_html = f"<a href='{safe_url}' style='color:#60a5fa; text-decoration:underline;'>{safe_url}</a>"

            lbl_link = QLabel(link_html)
            lbl_link.setTextFormat(Qt.TextFormat.RichText)
            lbl_link.setOpenExternalLinks(False)
            lbl_link.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            lbl_link.setToolTip(f"Kliknij, aby otworzyć stronę w domyślnej przeglądarce:\n{url_lbl}")
            lbl_link.setStyleSheet("padding-left: 6px; padding-right: 6px; background: transparent;")
            lbl_link.linkActivated.connect(self._open_url_in_default_browser)
            self.table_day_web.setCellWidget(row, 3, lbl_link)

    def _on_web_table_cell_clicked(self, row: int, col: int):
        if col in (2, 3):
            it = self.table_day_web.item(row, col)
            url = it.data(Qt.ItemDataRole.UserRole) if it else ""
            if url:
                self._open_url_in_default_browser(str(url))

    def _open_url_in_default_browser(self, url: str):
        target = (url or "").strip()
        if not target:
            return
        if not target.startswith(("http://", "https://")):
            target = "https://" + target

        # If running under root (pkexec/sudo), launch xdg-open as the logged-in desktop user
        if os.geteuid() == 0:
            sudo_user = os.environ.get("SUDO_USER") or os.environ.get("PKEXEC_UID")
            if sudo_user and str(sudo_user).isdigit():
                try:
                    sudo_user = pwd.getpwuid(int(sudo_user)).pw_name
                except Exception:
                    sudo_user = None
            if sudo_user and sudo_user != "root":
                try:
                    pw = pwd.getpwnam(sudo_user)
                    env = os.environ.copy()
                    env["HOME"] = pw.pw_dir
                    env["USER"] = sudo_user
                    env["XDG_RUNTIME_DIR"] = f"/run/user/{pw.pw_uid}"
                    subprocess.Popen(
                        ["runuser", "-u", sudo_user, "--", "xdg-open", target],
                        env=env,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    return
                except Exception:
                    pass

        if not QDesktopServices.openUrl(QUrl(target)):
            try:
                subprocess.Popen(["xdg-open", target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass

    def _on_export_activity_pdf(self, section: str = "both"):
        if not self.selected_username:
            return
        day_str = self._get_selected_activity_day()
        apps_filtered, web_filtered = self._get_filtered_activity_lists()

        suffix_map = {
            "apps": "programy",
            "web": "strony_www",
            "both": "pelna_historia",
        }
        default_name = f"historia_{self.selected_username}_{day_str}_{suffix_map.get(section, 'raport')}.pdf"
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Zapisz raport historii aktywności do pliku PDF",
            os.path.join(os.path.expanduser("~"), default_name),
            "Pliki PDF (*.pdf)",
        )
        if not save_path:
            return
        if not save_path.lower().endswith(".pdf"):
            save_path += ".pdf"

        try:
            u_dict = self._get_selected_user_dict() or {}
            fname = u_dict.get("fullname") or self.selected_username

            html_parts = [
                "<html><head><meta charset='utf-8'>",
                "<style>",
                "body { font-family: 'DejaVu Sans', 'Roboto', sans-serif; color: #18181b; font-size: 10pt; }",
                "h1 { color: #9b1b30; font-size: 16pt; margin-bottom: 4px; }",
                "h2 { color: #27272a; font-size: 12pt; margin-top: 18px; margin-bottom: 6px; border-bottom: 1px solid #d4d4d8; padding-bottom: 4px; }",
                "p.meta { color: #52525b; font-size: 9.5pt; margin-top: 0; margin-bottom: 14px; }",
                "table { width: 100%; border-collapse: collapse; margin-top: 6px; }",
                "th { background-color: #f4f4f5; color: #18181b; font-weight: bold; text-align: left; padding: 6px; border: 1px solid #d4d4d8; font-size: 9pt; }",
                "td { padding: 6px; border: 1px solid #e4e4e7; font-size: 9pt; word-wrap: break-word; }",
                "</style></head><body>",
                f"<h1>PolonOS Opiekun 1.0 – Raport historii aktywności</h1>",
                f"<p class='meta'>Konto dziecka: <b>{html.escape(fname)} ({html.escape(self.selected_username)})</b> &nbsp;|&nbsp; "
                f"Dzień aktywności: <b>{html.escape(day_str)}</b> &nbsp;|&nbsp; "
                f"Wygenerowano: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>",
            ]

            if section in ("both", "apps"):
                html_parts.append("<h2>Komunikatory, przeglądarki, gry i zainstalowane programy (Czas korzystania)</h2>")
                if not apps_filtered:
                    html_parts.append("<p>Brak zarejestrowanej aktywności programów w wybranym dniu.</p>")
                else:
                    html_parts.append(
                        "<table><thead><tr>"
                        "<th>Program / Aplikacja</th><th>Kategoria</th><th>Godziny aktywności</th><th>Czas korzystania</th>"
                        "</tr></thead><tbody>"
                    )
                    for a in apps_filtered:
                        name = html.escape(str(a.get("name", "")))
                        cat = html.escape(str(a.get("category", "")))
                        first_s = a.get("first_seen", "")
                        last_s = a.get("last_seen", "")
                        hours_txt = f"{first_s} – {last_s}" if (first_s and last_s and first_s != last_s) else (first_s or "—")
                        dur_txt = format_seconds_hm(int(a.get("duration_seconds", 0)))
                        html_parts.append(
                            f"<tr><td><b>{name}</b></td><td>{cat}</td><td>{html.escape(hours_txt)}</td><td><b>{html.escape(dur_txt)}</b></td></tr>"
                        )
                    html_parts.append("</tbody></table>")

            if section in ("both", "web"):
                html_parts.append("<h2>Odwiedzone strony internetowe i podstrony (Historia dnia)</h2>")
                if not web_filtered:
                    html_parts.append("<p>Brak zarejestrowanych stron internetowych w wybranym dniu.</p>")
                else:
                    html_parts.append(
                        "<table><thead><tr>"
                        "<th width='12%'>Godzina</th><th width='18%'>Przeglądarka</th><th width='22%'>Domena</th><th width='48%'>Tytuł i adres URL</th>"
                        "</tr></thead><tbody>"
                    )
                    for w in web_filtered:
                        t_str = html.escape(str(w.get("time", "")))
                        br_str = html.escape(str(w.get("browser", "")))
                        dom_str = html.escape(str(w.get("domain", "")))
                        title_str = html.escape(str(w.get("title", "")))
                        url_str = html.escape(str(w.get("url", "")))
                        full_desc = f"<b>{title_str}</b><br/><span style='color:#2563eb;'>{url_str}</span>" if title_str else url_str
                        html_parts.append(
                            f"<tr><td>{t_str}</td><td>{br_str}</td><td><b>{dom_str}</b></td><td>{full_desc}</td></tr>"
                        )
                    html_parts.append("</tbody></table>")

            html_parts.append("</body></html>")

            writer = QPdfWriter(save_path)
            writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
            writer.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter)
            doc = QTextDocument()
            doc.setHtml("".join(html_parts))
            print_fn = getattr(doc, "print", None) or getattr(doc, "print_", None)
            if callable(print_fn):
                print_fn(writer)
            else:
                from PySide6.QtGui import QPainter
                painter = QPainter(writer)
                doc.drawContents(painter)
                painter.end()

            try:
                os.chmod(save_path, 0o644)
            except Exception:
                pass

            QMessageBox.information(
                self,
                "Zapisano plik PDF",
                f"Raport historii aktywności został pomyślnie zapisany do pliku:\n{save_path}",
            )
        except Exception as e:
            QMessageBox.warning(
                self,
                "Błąd generowania PDF",
                f"Nie udało się wygenerować pliku PDF:\n{e}",
            )

    # ------------------------------------------------------------------
    # Polkit-Protected Administrative Actions
    # ------------------------------------------------------------------
    def _on_save_config_clicked(self):
        if not self.selected_username:
            return
        cfg = self._collect_ui_into_config()
        ok, err = self.client.set_user_config(self.selected_username, cfg)
        if ok:
            self._unsaved_changes = False
            self._update_save_button_state()
            self.refresh_all(load_config_into_form=True)
            QMessageBox.information(
                self,
                "Zapisano ustawienia",
                f"Pomyślnie zapisano i aktywowano reguły kontroli rodzicielskiej dla konta '{self.selected_username}'.",
            )
        else:
            QMessageBox.warning(self, "Błąd zapisu ustawień", err or "Nie udało się zapisać konfiguracji.")

    def _on_bonus_time_clicked(self, minutes: int):
        if not self.selected_username:
            return
        ok, err = self.client.add_bonus_time(self.selected_username, minutes)
        if ok:
            self.refresh_all(load_config_into_form=False)
        else:
            QMessageBox.warning(self, "Błąd zmiany czasu", err)

    def _on_reset_today_clicked(self):
        if not self.selected_username:
            return
        ok, err = self.client.reset_today_usage(self.selected_username)
        if ok:
            self.refresh_all(load_config_into_form=False)
        else:
            QMessageBox.warning(self, "Błąd resetowania licznika", err)

    def _on_force_logout_clicked(self):
        if not self.selected_username:
            return
        ans = QMessageBox.question(
            self,
            "Potwierdzenie wylogowania",
            f"Czy na pewno chcesz natychmiast wylogować użytkownika '{self.selected_username}'?\nNiezapisana praca na tym koncie może zostać utracona.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        ok, err = self.client.force_logout(self.selected_username)
        if ok:
            self.refresh_all(load_config_into_form=False)
        else:
            QMessageBox.warning(self, "Błąd wylogowania", err)

    def _on_create_child_clicked(self):
        dlg = CreateChildAccountDialog(self)
        if dlg.exec():
            ok, err = self.client.create_child_user(dlg.username, dlg.fullname, dlg.password)
            if ok:
                self.selected_username = dlg.username
                self._unsaved_changes = False
                self.refresh_all(load_config_into_form=True)
                QMessageBox.information(
                    self,
                    "Konto utworzone",
                    f"Pomyślnie utworzono konto dziecka '{dlg.username}' i włączono dla niego ochronę PolonOS Opiekun.",
                )
            else:
                QMessageBox.warning(self, "Błąd tworzenia konta", err)

    def _on_start_daemon_clicked(self):
        ok, err = self.client.ensure_daemon_service()
        if ok:
            self.refresh_all(load_config_into_form=False)
        else:
            QMessageBox.warning(self, "Błąd uruchamiania usługi", err)

    def _on_about_clicked(self):
        dlg = AboutDialog(self)
        dlg.exec()
