"""
Stylesheet definitions for PolonOS Opiekun.
Matches the dark theme of PolonOS Kalendarz (#161616 / #1e1e1e / #c22e45)
with standard Roboto typography and universal cross-DE rendering.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CHECKED_SVG_PATH = os.path.join(BASE_DIR, "checked.png").replace("\\", "/")
PLUS_SVG_PATH = os.path.join(BASE_DIR, "plus.png").replace("\\", "/")
MINUS_SVG_PATH = os.path.join(BASE_DIR, "minus.png").replace("\\", "/")

POLONOS_OPIEKUN_DARK_STYLE_TEMPLATE = """
QMainWindow, QDialog {
    background-color: #161616;
    color: #f4f4f5;
    font-family: 'Roboto', 'DejaVu Sans', 'Inter', sans-serif;
}

QWidget {
    color: #f4f4f5;
    font-family: 'Roboto', 'DejaVu Sans', 'Inter', sans-serif;
}

#scroll_content {
    background-color: #161616;
}

#sidebar_scroll_content {
    background-color: #1e1e1e;
}

/* Left Sidebar (matching PolonOS Kalendarz #sidebar) */
#sidebar {
    background-color: #1e1e1e;
    border-right: 1px solid #2d2d2d;
    min-width: 285px;
    max-width: 310px;
}

#sidebar_header {
    background-color: #181818;
    border-bottom: 1px solid #2d2d2d;
}

#sidebar_section_label {
    color: #a1a1aa;
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 0.8px;
}

/* Top Navigation Bar (matching PolonOS Kalendarz #top_bar) */
#top_bar {
    background-color: #111111;
    border-bottom: 1px solid #2d2d2d;
}

#top_bar_title {
    color: #ffffff;
    font-size: 15px;
    font-weight: bold;
}

#top_bar_subtitle {
    color: #a1a1aa;
    font-size: 12px;
}

/* Navigation Tabs */
QTabWidget::pane {
    border: none;
    background-color: #161616;
}

QTabBar::tab {
    background-color: #1e1e1e;
    color: #a1a1aa;
    padding: 11px 22px;
    margin-right: 4px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: bold;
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

/* Cards & Containers */
#card_frame, QFrame.card_frame {
    background-color: #1e1e1e;
    border: 1px solid #323238;
    border-left: 3px solid #c22e45;
    border-radius: 10px;
}

#section_icon_badge {
    background-color: #2b1b1f;
    border: 1px solid #c22e45;
    border-radius: 7px;
    color: #ffffff;
    font-size: 15px;
    font-weight: bold;
}

#section_header_title {
    color: #ffffff;
    font-size: 18px;
    font-weight: bold;
    letter-spacing: 0.2px;
}

#section_divider {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #c22e45, stop:0.45 #2d2d35, stop:1 transparent);
    min-height: 1px;
    max-height: 1px;
}

#stat_card, QFrame.stat_card {
    background-color: #202020;
    border: 1px solid #2d2d2d;
    border-left: 4px solid #c22e45;
    border-radius: 8px;
}

#stat_card_title {
    color: #a1a1aa;
    font-size: 12px;
    font-weight: 500;
}

#stat_card_value {
    color: #ffffff;
    font-size: 20px;
    font-weight: bold;
}

/* User Account Card in Sidebar */
QFrame#user_card {
    background-color: #242424;
    border: 1px solid #2d2d2d;
    border-radius: 8px;
}

QFrame#user_card:hover {
    background-color: #2a2a2a;
    border-color: #52525b;
}

QFrame#user_card[selected="true"] {
    background-color: #2b1b1f;
    border: 1.5px solid #c22e45;
}

/* Scroll Areas */
QScrollArea {
    border: none;
    background-color: transparent;
}

/* General Buttons (matching PolonOS Kalendarz) */
QPushButton {
    background-color: #242424;
    color: #f4f4f5;
    border: 1px solid #2d2d2d;
    border-radius: 6px;
    padding: 8px 14px;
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
    background-color: #1a1a1a;
    color: #52525b;
    border-color: #242424;
}

/* Primary Accent Button (PolonOS Kalendarz Crimson Gradient) */
QPushButton#primary_btn, QPushButton.primary_btn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #c22e45, stop:1 #9b1b30);
    color: #ffffff;
    border: none;
    font-weight: bold;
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

/* Danger / Action Button */
QPushButton#danger_btn, QPushButton.danger_btn {
    background-color: #451a1a;
    color: #fca5a5;
    border: 1px solid #7f1d1d;
    font-weight: bold;
}

QPushButton#danger_btn:hover, QPushButton.danger_btn:hover {
    background-color: #7f1d1d;
    color: #ffffff;
}

/* Success Button */
QPushButton#success_btn, QPushButton.success_btn {
    background-color: #064e3b;
    color: #a7f3d0;
    border: 1px solid #047857;
    font-weight: bold;
}

QPushButton#success_btn:hover, QPushButton.success_btn:hover {
    background-color: #047857;
    color: #ffffff;
}

/* Quick Preset Pills */
QPushButton.preset_pill {
    background-color: #1a1a1a;
    color: #d4d4d8;
    border: 1px solid #2d2d2d;
    border-radius: 15px;
    padding: 6px 14px;
    font-size: 12px;
}

QPushButton.preset_pill:hover {
    background-color: #2d2d2d;
    border-color: #c22e45;
    color: #ffffff;
}

QPushButton.preset_pill:checked {
    background-color: #c22e45;
    color: #ffffff;
    border-color: #c22e45;
    font-weight: bold;
}

/* Compact Table Action Buttons */
QPushButton#table_btn, QPushButton.table_btn {
    background-color: #27272a;
    color: #f4f4f5;
    border: 1px solid #3f3f46;
    border-radius: 5px;
    padding: 2px 12px;
    font-size: 12px;
    font-weight: 500;
    min-height: 24px;
    max-height: 28px;
}

QPushButton#table_btn:hover, QPushButton.table_btn:hover {
    background-color: #3f3f46;
    border-color: #c22e45;
    color: #ffffff;
}

QPushButton#table_btn_danger, QPushButton.table_btn_danger {
    background-color: #451a1a;
    color: #fca5a5;
    border: 1px solid #9b1b30;
    border-radius: 5px;
    padding: 2px 12px;
    font-size: 12px;
    font-weight: bold;
    min-height: 24px;
    max-height: 28px;
}

QPushButton#table_btn_danger:hover, QPushButton.table_btn_danger:hover {
    background-color: #9b1b30;
    border-color: #e15265;
    color: #ffffff;
}

/* Inputs, SpinBoxes, TimeEdits */
QLineEdit, QComboBox {
    background-color: #18181b;
    border: 1px solid #2d2d2d;
    border-radius: 6px;
    color: #f4f4f5;
    padding: 7px 12px;
    font-size: 13px;
}

QSpinBox, QTimeEdit {
    background-color: #18181b;
    border: 1.5px solid #3f3f46;
    border-radius: 7px;
    color: #ffffff;
    padding: 6px 68px 6px 12px;
    font-size: 14px;
    font-weight: bold;
    min-height: 26px;
    min-width: 90px;
}

QLineEdit:focus, QSpinBox:focus, QTimeEdit:focus, QComboBox:focus {
    border-color: #c22e45;
}

QSpinBox:disabled, QTimeEdit:disabled {
    background-color: #141416;
    color: #71717a;
    border-color: #27272a;
}

/* Large side-by-side [-] and [+] buttons inside QSpinBox and QTimeEdit */
QSpinBox::down-button, QTimeEdit::down-button {
    subcontrol-origin: border;
    subcontrol-position: center right;
    right: 34px;
    width: 28px;
    height: 28px;
    background-color: #27272a;
    border: 1px solid #c22e45;
    border-radius: 5px;
    image: url(MINUS_SVG_URL);
}

QSpinBox::up-button, QTimeEdit::up-button {
    subcontrol-origin: border;
    subcontrol-position: center right;
    right: 4px;
    width: 28px;
    height: 28px;
    background-color: #c22e45;
    border: 1px solid #e15265;
    border-radius: 5px;
    image: url(PLUS_SVG_URL);
}

QSpinBox::down-arrow, QTimeEdit::down-arrow {
    image: url(MINUS_SVG_URL);
    width: 14px;
    height: 14px;
}

QSpinBox::up-arrow, QTimeEdit::up-arrow {
    image: url(PLUS_SVG_URL);
    width: 14px;
    height: 14px;
}

QSpinBox::down-button:hover, QTimeEdit::down-button:hover {
    background-color: #3f3f46;
    border-color: #e15265;
}

QSpinBox::up-button:hover, QTimeEdit::up-button:hover {
    background-color: #d9384b;
    border-color: #fca5a5;
}

QSpinBox::down-button:pressed, QTimeEdit::down-button:pressed,
QSpinBox::up-button:pressed, QTimeEdit::up-button:pressed {
    background-color: #7f1d1d;
}

QSpinBox::down-button:disabled, QTimeEdit::down-button:disabled,
QSpinBox::up-button:disabled, QTimeEdit::up-button:disabled {
    background-color: #1f1f23;
    border-color: #2d2d35;
}

QComboBox QAbstractItemView {
    background-color: #1e1e1e;
    border: 1px solid #c22e45;
    color: #f4f4f5;
    selection-background-color: #9b1b30;
    selection-color: #ffffff;
}

/* Lists & Tables */
QListWidget, QTableWidget {
    background-color: #18181b;
    border: 1px solid #2d2d2d;
    border-radius: 8px;
    color: #e4e4e7;
    gridline-color: #27272a;
    padding: 4px;
}

QListWidget::item {
    padding: 7px 8px;
    border-radius: 4px;
}

QTableWidget::item {
    padding: 4px 8px;
    border-radius: 4px;
}

QListWidget::item:hover, QTableWidget::item:hover {
    background-color: #27272a;
}

QListWidget::item:selected, QTableWidget::item:selected {
    background-color: #9b1b30;
    color: #ffffff;
}

QHeaderView::section {
    background-color: #141414;
    color: #a1a1aa;
    padding: 8px 12px;
    border: none;
    border-bottom: 1px solid #2d2d2d;
    font-weight: bold;
    font-size: 12px;
}

/* Checkboxes & Item View Check Indicators (Red border matching PolonOS Opiekun accent) */
QCheckBox {
    color: #d4d4d8;
    font-size: 13px;
    spacing: 8px;
}

QCheckBox::indicator,
QListWidget::indicator,
QListView::indicator,
QTableWidget::indicator,
QTableView::indicator,
QTreeWidget::indicator,
QAbstractItemView::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 2px solid #c22e45;
    background-color: #141417;
}

QCheckBox::indicator:hover,
QListWidget::indicator:hover,
QListView::indicator:hover,
QTableWidget::indicator:hover,
QTableView::indicator:hover,
QTreeWidget::indicator:hover,
QAbstractItemView::indicator:hover {
    border: 2px solid #e15265;
    background-color: #2b1b1f;
}

QCheckBox::indicator:checked,
QListWidget::indicator:checked,
QListView::indicator:checked,
QTableWidget::indicator:checked,
QTableView::indicator:checked,
QTreeWidget::indicator:checked,
QAbstractItemView::indicator:checked {
    background-color: #c22e45;
    border: 2px solid #e15265;
    image: url(CHECKED_SVG_URL);
}

/* ProgressBar */
QProgressBar {
    background-color: #141414;
    border: 1px solid #2d2d2d;
    border-radius: 6px;
    text-align: center;
    color: #ffffff;
    font-weight: bold;
    font-size: 12px;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #c22e45, stop:1 #e15265);
    border-radius: 5px;
}

/* Sliders */
QSlider::groove:horizontal {
    border: 1px solid #2d2d2d;
    height: 6px;
    background: #141414;
    margin: 2px 0;
    border-radius: 3px;
}

QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #9b1b30, stop:1 #c22e45);
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background: #ffffff;
    border: 2px solid #c22e45;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}

QSlider::handle:horizontal:hover {
    background: #f4f4f5;
    border-color: #e15265;
}

/* ScrollBars (matching PolonOS Kalendarz) */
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
    background-color: #9b1b30;
}

QScrollBar::add-line, QScrollBar::sub-line {
    border: none;
    background: none;
}

/* Tooltips */
QToolTip {
    background-color: #1e1e1e;
    color: #f4f4f5;
    border: 1px solid #2d2d2d;
    border-radius: 4px;
    padding: 6px;
}
"""

POLONOS_OPIEKUN_DARK_STYLE = (
    POLONOS_OPIEKUN_DARK_STYLE_TEMPLATE
    .replace("CHECKED_SVG_URL", CHECKED_SVG_PATH)
    .replace("PLUS_SVG_URL", PLUS_SVG_PATH)
    .replace("MINUS_SVG_URL", MINUS_SVG_PATH)
)
