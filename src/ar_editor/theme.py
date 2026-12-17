# -*- coding: utf-8 -*-
"""الثيمات (داكن/فاتح) وتنسيقات QSS الخاصة بمحرر AR Editor."""

from __future__ import annotations

from string import Template

DARK = {
    "name": "dark",
    "display_name": "داكن",
    "bg": "#1e1f22",
    "editor_bg": "#1e1f22",
    "panel": "#25262b",
    "panel_alt": "#2b2d33",
    "border": "#34363d",
    "fg": "#e6e8eb",
    "muted": "#8b909a",
    "accent": "#4c8dff",
    "accent_hover": "#6aa1ff",
    "selection": "#2b4a78",
    "line_highlight": "#282a30",
    "gutter_bg": "#1e1f22",
    "gutter_fg": "#5c6370",
    "gutter_current": "#d5d9e0",
    "error_bg": "#4a1f24",
    "error_marker": "#f85149",
    "search_bg": "#4d3f12",
    "search_current": "#8a6d1a",
    "bracket_bg": "#3a4a5f",
    "input_bg": "#1a1b1e",
    "button_bg": "#33353c",
    "button_hover": "#3d4048",
    "tab_bg": "#1a1b1e",
    "tab_active": "#25262b",
    "success": "#3fb950",
    "error": "#f85149",
    "warning": "#d29922",
    "console_bg": "#16171a",
    # ألوان الصياغة
    "keyword": "#c586c0",
    "builtin": "#4ec9b0",
    "string": "#ce9178",
    "comment": "#6a9955",
    "number": "#b5cea8",
    "operator": "#d4d4d4",
    "function": "#dcdcaa",
    "class": "#4ec9b0",
    "decorator": "#dcdcaa",
    "self": "#569cd6",
    "module": "#4ec9b0",
    "constant": "#569cd6",
    "identifier": "#e6e8eb",
}

LIGHT = {
    "name": "light",
    "display_name": "فاتح",
    "bg": "#f6f8fa",
    "editor_bg": "#ffffff",
    "panel": "#f3f4f6",
    "panel_alt": "#e9ebef",
    "border": "#d0d7de",
    "fg": "#1f2328",
    "muted": "#656d76",
    "accent": "#0969da",
    "accent_hover": "#218bff",
    "selection": "#b6d7ff",
    "line_highlight": "#f0f6ff",
    "gutter_bg": "#f6f8fa",
    "gutter_fg": "#9aa0a6",
    "gutter_current": "#1f2328",
    "error_bg": "#ffd7d5",
    "error_marker": "#cf222e",
    "search_bg": "#fff3b0",
    "search_current": "#ffd33d",
    "bracket_bg": "#cfe3ff",
    "input_bg": "#ffffff",
    "button_bg": "#e9ebef",
    "button_hover": "#d8dde4",
    "tab_bg": "#e9ebef",
    "tab_active": "#ffffff",
    "success": "#1a7f37",
    "error": "#cf222e",
    "warning": "#9a6700",
    "console_bg": "#ffffff",
    # ألوان الصياغة
    "keyword": "#af00db",
    "builtin": "#267f99",
    "string": "#a31515",
    "comment": "#008000",
    "number": "#098658",
    "operator": "#1f2328",
    "function": "#795e26",
    "class": "#267f99",
    "decorator": "#795e26",
    "self": "#0000ff",
    "module": "#267f99",
    "constant": "#0000ff",
    "identifier": "#1f2328",
}

THEMES = {"dark": DARK, "light": LIGHT}


def get_theme(name: str) -> dict:
    return THEMES.get(name, DARK)


_QSS = Template(
    """
* {
    font-family: "Segoe UI", "Tahoma", "Arial", sans-serif;
    font-size: 13px;
    color: $fg;
}
QMainWindow, QDialog {
    background: $bg;
}
QMenuBar {
    background: $panel;
    border-bottom: 1px solid $border;
    padding: 2px 4px;
}
QMenuBar::item {
    padding: 5px 10px;
    border-radius: 4px;
    background: transparent;
}
QMenuBar::item:selected {
    background: $button_hover;
}
QMenu {
    background: $panel;
    border: 1px solid $border;
    padding: 5px;
    border-radius: 6px;
}
QMenu::item {
    padding: 6px 28px 6px 26px;
    border-radius: 4px;
}
QMenu::item:selected {
    background: $accent;
    color: #ffffff;
}
QMenu::item:disabled {
    color: $muted;
}
QMenu::separator {
    height: 1px;
    background: $border;
    margin: 5px 8px;
}
QToolBar {
    background: $panel;
    border: none;
    border-bottom: 1px solid $border;
    spacing: 3px;
    padding: 4px 8px;
}
QToolBar::separator {
    background: $border;
    width: 1px;
    margin: 4px 6px;
}
QToolButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 4px 7px;
    color: $fg;
}
QToolButton:hover {
    background: $button_hover;
    border-color: $border;
}
QToolButton:pressed {
    background: $button_bg;
}
QToolButton:disabled {
    color: $muted;
}
QToolButton:checked {
    background: $selection;
    border-color: $accent;
}
QDockWidget {
    color: $fg;
    font-weight: 600;
}
QDockWidget::title {
    background: $panel;
    padding: 6px 10px;
    border-bottom: 1px solid $border;
}
QTabWidget::pane {
    border: none;
    background: $editor_bg;
}
QTabBar {
    background: $tab_bg;
    qproperty-drawBase: 0;
}
QTabBar::tab {
    background: $tab_bg;
    color: $muted;
    padding: 8px 14px;
    border-right: 1px solid $border;
    border-top: 2px solid transparent;
    min-width: 70px;
}
QTabBar::tab:selected {
    background: $tab_active;
    color: $fg;
    border-top: 2px solid $accent;
}
QTabBar::tab:hover {
    color: $fg;
}
QPlainTextEdit, QTextEdit {
    background: $editor_bg;
    color: $fg;
    border: none;
    selection-background-color: $selection;
    selection-color: #ffffff;
}
QLineEdit {
    background: $input_bg;
    border: 1px solid $border;
    border-radius: 5px;
    padding: 5px 8px;
    color: $fg;
    selection-background-color: $selection;
    selection-color: #ffffff;
}
QLineEdit:focus {
    border-color: $accent;
}
QPushButton {
    background: $button_bg;
    border: 1px solid $border;
    border-radius: 5px;
    padding: 6px 14px;
    color: $fg;
}
QPushButton:hover {
    background: $button_hover;
}
QPushButton:pressed {
    background: $accent;
    color: #ffffff;
}
QPushButton:disabled {
    color: $muted;
}
QPushButton#RunButton {
    background: #238636;
    border-color: #2ea043;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#RunButton:hover {
    background: #2ea043;
}
QPushButton#StopButton {
    background: #b62324;
    border-color: #d13438;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#StopButton:hover {
    background: #d13438;
}
QPushButton#StopButton:disabled {
    background: $button_bg;
    border-color: $border;
    color: $muted;
}
QPushButton#LinkButton {
    background: transparent;
    border: none;
    color: $accent;
    padding: 4px 6px;
    text-align: left;
}
QPushButton#LinkButton:hover {
    color: $accent_hover;
    text-decoration: underline;
}
QTreeView, QListWidget, QListView, QTableWidget {
    background: $panel;
    alternate-background-color: $panel_alt;
    border: none;
    outline: 0;
    gridline-color: $border;
}
QListView::item, QTableWidget::item {
    padding: 4px 6px;
}
QListView::item:hover, QTableWidget::item:hover {
    background: $button_hover;
}
QListView::item:selected, QTableWidget::item:selected {
    background: $selection;
    color: #ffffff;
}
QTreeView::item {
    padding: 3px 2px;
    border-radius: 3px;
}
QTreeView::item:hover, QListWidget::item:hover {
    background: $button_hover;
}
QTreeView::item:selected, QListWidget::item:selected {
    background: $selection;
    color: #ffffff;
}
QHeaderView::section {
    background: $panel;
    border: none;
    padding: 4px;
}
QStatusBar {
    background: $panel;
    border-top: 1px solid $border;
    color: $muted;
}
QStatusBar::item {
    border: none;
}
QStatusBar QLabel {
    color: $muted;
    padding: 0 6px;
}
QScrollBar:vertical {
    background: transparent;
    width: 11px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: $button_hover;
    border-radius: 5px;
    min-height: 24px;
    margin: 2px;
}
QScrollBar::handle:vertical:hover {
    background: $muted;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QScrollBar:horizontal {
    background: transparent;
    height: 11px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background: $button_hover;
    border-radius: 5px;
    min-width: 24px;
    margin: 2px;
}
QScrollBar::handle:horizontal:hover {
    background: $muted;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: transparent;
}
QComboBox, QSpinBox {
    background: $input_bg;
    border: 1px solid $border;
    border-radius: 5px;
    padding: 4px 8px;
    color: $fg;
}
QComboBox:focus, QSpinBox:focus {
    border-color: $accent;
}
QComboBox QAbstractItemView {
    background: $panel;
    border: 1px solid $border;
    selection-background-color: $accent;
    selection-color: #ffffff;
    outline: 0;
}
QCheckBox {
    spacing: 8px;
}
QToolTip {
    background: $panel_alt;
    color: $fg;
    border: 1px solid $border;
    padding: 4px 6px;
}
QSplitter::handle {
    background: $border;
}
QSplitter::handle:horizontal {
    width: 1px;
}
QSplitter::handle:vertical {
    height: 1px;
}
#FindBar {
    background: $panel_alt;
    border-bottom: 1px solid $border;
}
#FindBar QLineEdit {
    padding: 4px 8px;
    min-width: 180px;
}
#ConsoleOutput {
    background: $console_bg;
    color: $fg;
}
#ProblemsWidget {
    background: $panel;
    alternate-background-color: $panel_alt;
}
#WelcomePage {
    background: $editor_bg;
}
#WelcomeTitle {
    font-size: 22px;
    font-weight: 700;
    color: $fg;
}
#WelcomeSubtitle {
    color: $muted;
    font-size: 12px;
}
#SectionLabel {
    color: $muted;
    font-size: 11px;
    font-weight: 600;
}
#StatusBadge {
    color: $muted;
    padding: 0 8px;
}
#DockHeader {
    background: $panel;
    color: $muted;
    padding: 4px 8px;
    font-weight: 600;
}
#CompleterPopup {
    background: $panel;
    border: 1px solid $border;
    color: $fg;
    selection-background-color: $accent;
    selection-color: #ffffff;
    outline: 0;
    padding: 3px;
}
"""
)


def build_stylesheet(palette: dict) -> str:
    return _QSS.substitute(palette)
