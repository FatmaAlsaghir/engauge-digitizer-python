"""Colours and style sheet of the application (light and dark)."""
from string import Template

LIGHT = {
    "window": "#f6f8fb", "surface": "#ffffff", "border": "#d3dce5", "text": "#173147",
    "muted": "#5b7083", "hover": "#e3eeed", "accent": "#116960", "on_accent": "#ffffff",
    "canvas": "#e5ebf1",
}
DARK = {
    "window": "#111a22", "surface": "#1a2631", "border": "#2e3e4c", "text": "#e4ecf2",
    "muted": "#98abba", "hover": "#243541", "accent": "#4fc3b4", "on_accent": "#0c1c1a",
    "canvas": "#0b1218",
}

AXIS_COLOR = "#dc2626"
CURVE_COLORS = ["#7c3aed", "#0891b2", "#ca8a04", "#db2777", "#4d7c0f", "#1d4ed8"]

STYLE = Template("""
QWidget { background: $window; color: $text; font-size: 14px; }
QMenuBar, QMenu, QToolBar, QStatusBar { background: $surface; }
QMenuBar::item { padding: 6px 12px; background: transparent; }
QMenu { border: 1px solid $border; padding: 4px; }
QMenu::item { padding: 7px 28px; }
QMenuBar::item:selected, QMenu::item:selected { background: $hover; }
QMenu::item:disabled { color: $muted; }
QToolBar { border: none; border-bottom: 1px solid $border; padding: 8px; spacing: 6px; }
QToolBar::separator { background: $border; width: 1px; margin: 4px 8px; }
QToolButton { background: transparent; padding: 8px 14px; border-radius: 6px; }
QToolButton:hover { background: $hover; }
QToolButton:checked { background: $accent; color: $on_accent; font-weight: bold; }
QToolButton:disabled { color: $muted; }
QStatusBar { border-top: 1px solid $border; color: $muted; }
QPushButton, QLineEdit {
    background: $surface; border: 1px solid $border; border-radius: 6px; padding: 7px 12px; }
QPushButton:hover { background: $hover; }
QSpinBox, QComboBox { min-height: 32px; }
QPushButton:focus, QLineEdit:focus { border-color: $accent; }
QPushButton#primary { background: $accent; color: $on_accent; border-color: $accent;
    font-weight: bold; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid $muted;
    border-radius: 4px; background: $surface; }
QCheckBox::indicator:checked { background: $accent; border-color: $accent; }
QGraphicsView { border: 1px solid $border; }
QTabWidget::pane { border: 1px solid $border; border-radius: 6px; }
QTabBar::tab { padding: 9px 16px; color: $muted; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: $text; border-bottom-color: $accent; font-weight: bold; }
QLabel#heading { font-size: 18px; font-weight: bold; }
QLabel#section { font-weight: bold; margin-top: 14px; }
QLabel#muted { color: $muted; }
QSplitter::handle { background: transparent; }
""")


def style_sheet(colors):
    return STYLE.substitute(colors)
