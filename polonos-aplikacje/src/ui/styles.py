from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPalette, QColor

POLONOS_DARK_STYLE = """
QMainWindow, QDialog, QMessageBox {
    background-color: #161616;
    color: #f4f4f5;
    font-family: 'Inter', 'Segoe UI', Helvetica, Arial, sans-serif;
}

QWidget {
    color: #f4f4f5;
    font-family: 'Inter', 'Segoe UI', Helvetica, Arial, sans-serif;
}

QLabel {
    background: transparent;
}

#header_bar {
    background-color: #1e1e1e;
    border-bottom: 1px solid #2d2d2d;
    padding: 12px 20px;
}

#header_title {
    font-size: 20px;
    font-weight: bold;
    color: #ffffff;
}

#header_subtitle {
    font-size: 12px;
    color: #a1a1aa;
}

#bottom_bar {
    background-color: #1a1a1a;
    border-top: 1px solid #2d2d2d;
}

#loading_card {
    background-color: #1a1a1a;
    border: 2px solid #c22e45;
    border-radius: 12px;
    min-width: 460px;
    max-width: 520px;
    padding: 24px;
}

#batch_bar {
    background-color: #1a1a1a;
    border: 1px solid #2d2d2d;
    border-radius: 8px;
}

#upgrade_card {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #232323, stop:1 #1b1b1b);
    border: 1px solid #2d2d2d;
    border-radius: 14px;
}

#upgrade_card_foreign {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #232323, stop:1 #1b1b1b);
    border: 1px solid #7f1d1d;
    border-radius: 14px;
}

.title_text {
    color: #ffffff;
}

.body_text {
    color: #d4d4d8;
}

.muted_text {
    color: #a1a1aa;
}

.subtle_text {
    color: #71717a;
}

.accent_text {
    color: #c22e45;
}

QFrame#separator_line {
    color: #2d2d2d;
    background-color: #2d2d2d;
}

QTabWidget::pane {
    border: none;
    background-color: #161616;
}

QTabBar::tab {
    background-color: #1e1e1e;
    color: #a1a1aa;
    padding: 12px 24px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
    font-size: 13px;
    border: 1px solid #2d2d2d;
    border-bottom: none;
}

QTabBar::tab:selected {
    background-color: #161616;
    color: #c22e45;
    border-top: 3px solid #c22e45;
    border-left: 1px solid #2d2d2d;
    border-right: 1px solid #2d2d2d;
}

QTabBar::tab:hover:!selected {
    background-color: #242424;
    color: #ffffff;
}

#card_frame, .card_frame {
    background-color: #1e1e1e;
    border: 1px solid #2d2d2d;
    border-radius: 10px;
    padding: 16px;
}

#card_frame:hover {
    border-color: #3f3f46;
}

#inspector_frame {
    background-color: #1e1e1e;
    border: 1px solid #2d2d2d;
    border-radius: 8px;
    padding: 10px;
}

#stat_box {
    background-color: #1a1a1a;
    border: 1px solid #2d2d2d;
    border-radius: 8px;
    padding: 16px;
}

#stat_title {
    color: #a1a1aa;
    font-size: 12px;
    font-weight: 500;
}

#stat_value {
    color: #ffffff;
    font-size: 22px;
    font-weight: bold;
    margin-top: 4px;
}

QPushButton {
    background-color: #242424;
    color: #f4f4f5;
    border: 1px solid #2d2d2d;
    border-radius: 6px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #2d2d2d;
    border-color: #9b1b30;
    color: #ffffff;
}

QPushButton:pressed {
    background-color: #111111;
}

QPushButton:disabled {
    background-color: #18181b;
    color: #52525b;
    border-color: #27272a;
}

QPushButton#primary_btn, QPushButton.primary_btn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #c22e45, stop:1 #9b1b30);
    color: #ffffff;
    border: none;
    font-weight: bold;
    padding: 10px 22px;
    border-radius: 6px;
}

QPushButton#primary_btn:hover, QPushButton.primary_btn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #d9384b, stop:1 #c22e45);
}

QPushButton#primary_btn:pressed, QPushButton.primary_btn:pressed {
    background-color: #580f1b;
}

QPushButton#primary_btn:disabled, QPushButton.primary_btn:disabled {
    background: #2a1a1d;
    color: #7a5a60;
}

QPushButton#success_btn {
    background-color: #065f46;
    color: #a7f3d0;
    border: 1px solid #047857;
    font-weight: bold;
}

QPushButton#success_btn:hover {
    background-color: #047857;
    color: #ffffff;
}

QPushButton#danger_btn {
    background-color: #451a1a;
    color: #fca5a5;
    border: 1px solid #7f1d1d;
    font-weight: bold;
}

QPushButton#danger_btn:hover {
    background-color: #7f1d1d;
    color: #ffffff;
}

QPushButton#details_btn {
    background-color: #27272a;
    color: #f4f4f5;
    border: 1px solid #3f3f46;
    border-radius: 5px;
    padding: 0px 6px;
    font-size: 12px;
    min-height: 26px;
    max-height: 26px;
}

QPushButton#details_btn:hover {
    background-color: #3f3f46;
    border-color: #c22e45;
    color: #ffffff;
}

QPushButton.table_btn {
    background-color: #27272a;
    color: #f4f4f5;
    border: 1px solid #3f3f46;
    border-radius: 4px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 500;
    min-height: 24px;
    max-height: 24px;
}

QPushButton.table_btn:hover {
    background-color: #3f3f46;
    color: #ffffff;
    border-color: #c22e45;
}

QPushButton.table_btn_primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #c22e45, stop:1 #9b1b30);
    color: #ffffff;
    border: none;
    border-radius: 4px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: bold;
    min-height: 24px;
    max-height: 24px;
}

QPushButton.table_btn_primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #d9384b, stop:1 #c22e45);
}

QPushButton.table_btn_danger {
    background-color: #451a1a;
    color: #fca5a5;
    border: 1px solid #7f1d1d;
    border-radius: 4px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: bold;
    min-height: 24px;
    max-height: 24px;
}

QPushButton.table_btn_danger:hover {
    background-color: #7f1d1d;
    color: #ffffff;
}

#warning_box {
    background-color: #2e1d0c;
    border: 1px solid #78350f;
    border-left: 4px solid #f59e0b;
    border-radius: 8px;
    padding: 16px;
}

#warning_title {
    color: #fbbf24;
    font-size: 15px;
    font-weight: bold;
}

#warning_desc {
    color: #fef3c7;
    font-size: 13px;
    line-height: 1.4;
}

QLineEdit {
    background-color: #1a1a1a;
    border: 1px solid #2d2d2d;
    border-radius: 6px;
    color: #f4f4f5;
    padding: 9px 14px;
    font-size: 13px;
}

QLineEdit:focus {
    border-color: #c22e45;
}

QPushButton.category_pill {
    background-color: #1a1a1a;
    color: #a1a1aa;
    border: 1px solid #2d2d2d;
    border-radius: 16px;
    padding: 6px 14px;
    font-size: 12px;
}

QPushButton.category_pill:hover {
    background-color: #27272a;
    color: #ffffff;
}

QPushButton.category_pill:checked {
    background-color: #c22e45;
    color: #ffffff;
    border-color: #c22e45;
    font-weight: bold;
}

QTableWidget, QListWidget {
    background-color: #1e1e1e;
    alternate-background-color: #242424;
    border: 1px solid #2d2d2d;
    border-radius: 8px;
    color: #f4f4f5;
    gridline-color: #27272a;
}

QTableWidget::item, QListWidget::item {
    padding: 8px;
}

QTableWidget::item:selected, QListWidget::item:selected {
    background-color: #9b1b30;
    color: #ffffff;
}

QHeaderView::section {
    background-color: #18181b;
    color: #a1a1aa;
    padding: 8px 12px;
    border: none;
    border-bottom: 1px solid #2d2d2d;
    font-weight: 600;
}

QTableCornerButton::section {
    background-color: #18181b;
    border: none;
    border-bottom: 1px solid #2d2d2d;
}

QScrollBar:vertical, QScrollBar:horizontal {
    background-color: #111111;
    width: 8px;
    height: 8px;
    margin: 0px;
}

QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background-color: #2d2d2d;
    min-height: 20px;
    min-width: 20px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {
    background-color: #c22e45;
}

QScrollBar::add-line, QScrollBar::sub-line {
    border: none;
    background: none;
}

QProgressBar {
    background-color: #1a1a1a;
    border: 1px solid #2d2d2d;
    border-radius: 6px;
    text-align: center;
    color: #ffffff;
    font-weight: bold;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #c22e45, stop:1 #e15265);
    border-radius: 5px;
}

QPlainTextEdit#console_output {
    background-color: #0d0d0d;
    color: #38bdf8;
    font-family: 'Hack', 'Fira Code', 'DejaVu Sans Mono', monospace;
    font-size: 12px;
    border: 1px solid #2d2d2d;
    border-radius: 8px;
    padding: 10px;
}

QToolTip {
    background-color: #1e1e1e;
    color: #f4f4f5;
    border: 1px solid #2d2d2d;
    border-radius: 4px;
    padding: 6px;
}

QMenu {
    background-color: #1e1e1e;
    color: #f4f4f5;
    border: 1px solid #2d2d2d;
    padding: 6px;
}

QMenu::item {
    padding: 6px 20px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: #c22e45;
    color: #ffffff;
}

QCheckBox {
    spacing: 6px;
    background: transparent;
    color: #f4f4f5;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid #444444;
    background-color: #242424;
}

QCheckBox::indicator:hover {
    border-color: #c22e45;
}

QCheckBox::indicator:checked {
    background-color: #c22e45;
    border-color: #e15265;
    image: url("__CHECK_ICON_URL__");
}
"""

POLONOS_LIGHT_STYLE = """
QMainWindow, QDialog, QMessageBox {
    background-color: #f4f4f5;
    color: #18181b;
    font-family: 'Inter', 'Segoe UI', Helvetica, Arial, sans-serif;
}

QWidget {
    color: #18181b;
    font-family: 'Inter', 'Segoe UI', Helvetica, Arial, sans-serif;
}

QLabel {
    background: transparent;
}

#header_bar {
    background-color: #ffffff;
    border-bottom: 1px solid #e4e4e7;
    padding: 12px 20px;
}

#header_title {
    font-size: 20px;
    font-weight: bold;
    color: #18181b;
}

#header_subtitle {
    font-size: 12px;
    color: #71717a;
}

#bottom_bar {
    background-color: #ffffff;
    border-top: 1px solid #e4e4e7;
}

#loading_card {
    background-color: #ffffff;
    border: 2px solid #c22e45;
    border-radius: 12px;
    min-width: 460px;
    max-width: 520px;
    padding: 24px;
}

#batch_bar {
    background-color: #ffffff;
    border: 1px solid #e4e4e7;
    border-radius: 8px;
}

#upgrade_card {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #ffffff, stop:1 #f9fafb);
    border: 1px solid #e4e4e7;
    border-radius: 14px;
}

#upgrade_card_foreign {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #ffffff, stop:1 #fef2f2);
    border: 1px solid #fecaca;
    border-radius: 14px;
}

.title_text {
    color: #18181b;
}

.body_text {
    color: #3f3f46;
}

.muted_text {
    color: #52525b;
}

.subtle_text {
    color: #71717a;
}

.accent_text {
    color: #c22e45;
}

QFrame#separator_line {
    color: #e4e4e7;
    background-color: #e4e4e7;
}

QTabWidget::pane {
    border: none;
    background-color: #f4f4f5;
}

QTabBar::tab {
    background-color: #e4e4e7;
    color: #52525b;
    padding: 12px 24px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
    font-size: 13px;
    border: 1px solid #d4d4d8;
    border-bottom: none;
}

QTabBar::tab:selected {
    background-color: #f4f4f5;
    color: #c22e45;
    border-top: 3px solid #c22e45;
    border-left: 1px solid #d4d4d8;
    border-right: 1px solid #d4d4d8;
}

QTabBar::tab:hover:!selected {
    background-color: #ffffff;
    color: #18181b;
}

#card_frame, .card_frame {
    background-color: #ffffff;
    border: 1px solid #e4e4e7;
    border-radius: 10px;
    padding: 16px;
}

#card_frame:hover {
    border-color: #d4d4d8;
}

#inspector_frame {
    background-color: #ffffff;
    border: 1px solid #e4e4e7;
    border-radius: 8px;
    padding: 10px;
}

#stat_box {
    background-color: #ffffff;
    border: 1px solid #e4e4e7;
    border-radius: 8px;
    padding: 16px;
}

#stat_title {
    color: #71717a;
    font-size: 12px;
    font-weight: 500;
}

#stat_value {
    color: #18181b;
    font-size: 22px;
    font-weight: bold;
    margin-top: 4px;
}

QPushButton {
    background-color: #ffffff;
    color: #18181b;
    border: 1px solid #d4d4d8;
    border-radius: 6px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #f4f4f5;
    border-color: #c22e45;
    color: #18181b;
}

QPushButton:pressed {
    background-color: #e4e4e7;
}

QPushButton:disabled {
    background-color: #f4f4f5;
    color: #a1a1aa;
    border-color: #e4e4e7;
}

QPushButton#primary_btn, QPushButton.primary_btn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #c22e45, stop:1 #9b1b30);
    color: #ffffff;
    border: none;
    font-weight: bold;
    padding: 10px 22px;
    border-radius: 6px;
}

QPushButton#primary_btn:hover, QPushButton.primary_btn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #d9384b, stop:1 #c22e45);
}

QPushButton#primary_btn:pressed, QPushButton.primary_btn:pressed {
    background-color: #7f1d1d;
}

QPushButton#primary_btn:disabled, QPushButton.primary_btn:disabled {
    background: #e4e4e7;
    color: #a1a1aa;
}

QPushButton#success_btn {
    background-color: #d1fae5;
    color: #065f46;
    border: 1px solid #34d399;
    font-weight: bold;
}

QPushButton#success_btn:hover {
    background-color: #059669;
    color: #ffffff;
}

QPushButton#danger_btn {
    background-color: #fee2e2;
    color: #991b1b;
    border: 1px solid #f87171;
    font-weight: bold;
}

QPushButton#danger_btn:hover {
    background-color: #dc2626;
    color: #ffffff;
}

QPushButton#details_btn {
    background-color: #f4f4f5;
    color: #18181b;
    border: 1px solid #d4d4d8;
    border-radius: 5px;
    padding: 0px 6px;
    font-size: 12px;
    min-height: 26px;
    max-height: 26px;
}

QPushButton#details_btn:hover {
    background-color: #e4e4e7;
    border-color: #c22e45;
    color: #18181b;
}

QPushButton.table_btn {
    background-color: #f4f4f5;
    color: #18181b;
    border: 1px solid #d4d4d8;
    border-radius: 4px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 500;
    min-height: 24px;
    max-height: 24px;
}

QPushButton.table_btn:hover {
    background-color: #e4e4e7;
    color: #18181b;
    border-color: #c22e45;
}

QPushButton.table_btn_primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #c22e45, stop:1 #9b1b30);
    color: #ffffff;
    border: none;
    border-radius: 4px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: bold;
    min-height: 24px;
    max-height: 24px;
}

QPushButton.table_btn_primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #d9384b, stop:1 #c22e45);
}

QPushButton.table_btn_danger {
    background-color: #fee2e2;
    color: #991b1b;
    border: 1px solid #f87171;
    border-radius: 4px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: bold;
    min-height: 24px;
    max-height: 24px;
}

QPushButton.table_btn_danger:hover {
    background-color: #dc2626;
    color: #ffffff;
}

#warning_box {
    background-color: #fffbeb;
    border: 1px solid #fcd34d;
    border-left: 4px solid #f59e0b;
    border-radius: 8px;
    padding: 16px;
}

#warning_title {
    color: #b45309;
    font-size: 15px;
    font-weight: bold;
}

#warning_desc {
    color: #78350f;
    font-size: 13px;
    line-height: 1.4;
}

QLineEdit {
    background-color: #ffffff;
    border: 1px solid #d4d4d8;
    border-radius: 6px;
    color: #18181b;
    padding: 9px 14px;
    font-size: 13px;
}

QLineEdit:focus {
    border-color: #c22e45;
}

QPushButton.category_pill {
    background-color: #ffffff;
    color: #52525b;
    border: 1px solid #d4d4d8;
    border-radius: 16px;
    padding: 6px 14px;
    font-size: 12px;
}

QPushButton.category_pill:hover {
    background-color: #f4f4f5;
    color: #18181b;
}

QPushButton.category_pill:checked {
    background-color: #c22e45;
    color: #ffffff;
    border-color: #c22e45;
    font-weight: bold;
}

QTableWidget, QListWidget {
    background-color: #ffffff;
    alternate-background-color: #f4f4f5;
    border: 1px solid #e4e4e7;
    border-radius: 8px;
    color: #18181b;
    gridline-color: #e4e4e7;
}

QTableWidget::item, QListWidget::item {
    padding: 8px;
}

QTableWidget::item:selected, QListWidget::item:selected {
    background-color: #c22e45;
    color: #ffffff;
}

QHeaderView::section {
    background-color: #f4f4f5;
    color: #52525b;
    padding: 8px 12px;
    border: none;
    border-bottom: 1px solid #e4e4e7;
    font-weight: 600;
}

QTableCornerButton::section {
    background-color: #f4f4f5;
    border: none;
    border-bottom: 1px solid #e4e4e7;
}

QScrollBar:vertical, QScrollBar:horizontal {
    background-color: #f4f4f5;
    width: 8px;
    height: 8px;
    margin: 0px;
}

QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background-color: #d4d4d8;
    min-height: 20px;
    min-width: 20px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {
    background-color: #c22e45;
}

QScrollBar::add-line, QScrollBar::sub-line {
    border: none;
    background: none;
}

QProgressBar {
    background-color: #e4e4e7;
    border: 1px solid #d4d4d8;
    border-radius: 6px;
    text-align: center;
    color: #18181b;
    font-weight: bold;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #c22e45, stop:1 #e15265);
    border-radius: 5px;
}

QPlainTextEdit#console_output {
    background-color: #18181b;
    color: #38bdf8;
    font-family: 'Hack', 'Fira Code', 'DejaVu Sans Mono', monospace;
    font-size: 12px;
    border: 1px solid #d4d4d8;
    border-radius: 8px;
    padding: 10px;
}

QToolTip {
    background-color: #ffffff;
    color: #18181b;
    border: 1px solid #d4d4d8;
    border-radius: 4px;
    padding: 6px;
}

QMenu {
    background-color: #ffffff;
    color: #18181b;
    border: 1px solid #e4e4e7;
    padding: 6px;
}

QMenu::item {
    padding: 6px 20px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: #c22e45;
    color: #ffffff;
}

QCheckBox {
    spacing: 6px;
    background: transparent;
    color: #18181b;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid #a1a1aa;
    background-color: #ffffff;
}

QCheckBox::indicator:hover {
    border-color: #c22e45;
}

QCheckBox::indicator:checked {
    background-color: #c22e45;
    border-color: #e15265;
    image: url("__CHECK_ICON_URL__");
}
"""

try:
    from ui.assets_helper import get_check_icon_path
    _chk_icon = (get_check_icon_path() or "").replace("\\", "/")
    POLONOS_DARK_STYLE = POLONOS_DARK_STYLE.replace("__CHECK_ICON_URL__", _chk_icon)
    POLONOS_LIGHT_STYLE = POLONOS_LIGHT_STYLE.replace("__CHECK_ICON_URL__", _chk_icon)
except Exception:
    pass


def normalize_theme_mode(theme_mode: str) -> str:
    return "jasny" if theme_mode in ("jasny", "light", "system") else "ciemny"


def get_current_theme_mode() -> str:
    app = QApplication.instance()
    if app is not None:
        val = app.property("theme_mode")
        if val is not None:
            return normalize_theme_mode(str(val))
    return "ciemny"


def get_status_color(kind: str, theme_mode: str = None) -> str:
    mode = normalize_theme_mode(theme_mode) if theme_mode else get_current_theme_mode()
    if mode == "jasny":
        palette = {
            "success": "#059669",
            "warning": "#d97706",
            "error": "#dc2626",
            "info": "#0284c7",
            "muted": "#71717a",
            "danger_soft": "#b91c1c",
            "body": "#3f3f46",
        }
    else:
        palette = {
            "success": "#34d399",
            "warning": "#fbbf24",
            "error": "#f87171",
            "info": "#38bdf8",
            "muted": "#a1a1aa",
            "danger_soft": "#fca5a5",
            "body": "#d4d4d8",
        }
    return palette.get(kind, palette["muted"])


def get_theme_palette(theme_mode: str) -> QPalette:
    mode = normalize_theme_mode(theme_mode)
    pal = QPalette()
    if mode == "jasny":
        pal.setColor(QPalette.ColorRole.Window, QColor("#f4f4f5"))
        pal.setColor(QPalette.ColorRole.WindowText, QColor("#18181b"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#f4f4f5"))
        pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#18181b"))
        pal.setColor(QPalette.ColorRole.Text, QColor("#18181b"))
        pal.setColor(QPalette.ColorRole.Button, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor("#18181b"))
        pal.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.Highlight, QColor("#c22e45"))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    else:
        pal.setColor(QPalette.ColorRole.Window, QColor("#161616"))
        pal.setColor(QPalette.ColorRole.WindowText, QColor("#f4f4f5"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#1e1e1e"))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#242424"))
        pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#1e1e1e"))
        pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#f4f4f5"))
        pal.setColor(QPalette.ColorRole.Text, QColor("#f4f4f5"))
        pal.setColor(QPalette.ColorRole.Button, QColor("#242424"))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor("#f4f4f5"))
        pal.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
        pal.setColor(QPalette.ColorRole.Highlight, QColor("#9b1b30"))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    return pal


def apply_theme(theme_mode: str) -> str:
    mode = normalize_theme_mode(theme_mode)
    app = QApplication.instance()
    if app is not None:
        app.setProperty("theme_mode", mode)
        app.setPalette(get_theme_palette(mode))
        app.setStyleSheet(POLONOS_LIGHT_STYLE if mode == "jasny" else POLONOS_DARK_STYLE)
    return mode
