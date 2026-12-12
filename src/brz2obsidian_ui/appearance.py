"""The approved desktop appearance colors and artwork."""

from functools import lru_cache
from pathlib import Path
from string import Template

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

LIGHT = {
    "surround": "#ffffff",
    "hero": "#f4f2ff",
    "success": "#e9f7ef",
    "success_text": "#167154",
    "faint": "#f8f8fc",
    "sheet": "#ffffff",
    "chrome": "#ffffff",
    "field": "#ffffff",
    "divider": "#e6e4ef",
    "field_border": "#cdcbdc",
    "queue_focus": "#9085b3",
    "text": "#211f33",
    "muted": "#615f76",
    "accent": "#6443d6",
    "accent_hover": "#5630c7",
    "on_accent": "#ffffff",
    "info": "#f8f8fc",
    "info_line": "#6443d6",
    "hover": "#efedff",
    "selection": "#efedff",
    "disabled": "#f8f8fc",
    "disabled_text": "#77738b",
    "warning": "#fff4dc",
    "warning_border": "#eac988",
    "warning_line": "#884500",
    "error": "#fff0ed",
    "error_line": "#9d3e2f",
    "error_text": "#9d3e2f",
}
DARK = {
    "surround": "#1a1923",
    "hero": "#28233f",
    "success": "#18372f",
    "success_text": "#81dbb4",
    "faint": "#23222f",
    "sheet": "#1a1923",
    "chrome": "#1a1923",
    "field": "#211f2c",
    "divider": "#343341",
    "field_border": "#504e63",
    "queue_focus": "#736699",
    "text": "#f4f2fe",
    "muted": "#b6b3ca",
    "accent": "#b6a1ff",
    "accent_hover": "#cbbaff",
    "on_accent": "#221547",
    "info": "#23222f",
    "info_line": "#b6a1ff",
    "hover": "#332c53",
    "selection": "#332c53",
    "disabled": "#23222f",
    "disabled_text": "#aaa7bb",
    "warning": "#392c1c",
    "warning_border": "#6e522e",
    "warning_line": "#ffd28a",
    "error": "#432924",
    "error_line": "#ffae9f",
    "error_text": "#ffae9f",
}


def pixmap(
    name: str,
    size: int,
    *,
    dark_mode: bool,
    accent: bool = False,
    on_accent: bool = False,
    color_role: str | None = None,
) -> QPixmap:
    """Render a local Iris glyph at the current display's pixel density."""
    palette = DARK if dark_mode else LIGHT
    color = palette["muted"]
    if color_role is not None:
        color = palette[color_role]
    elif on_accent:
        color = palette["on_accent"]
    elif accent:
        color = palette["accent"]
    screen = QGuiApplication.primaryScreen()
    ratio = screen.devicePixelRatio() if screen else 1.0
    return _render_pixmap(name, size, color, ratio)


@lru_cache(maxsize=128)
def _render_pixmap(name: str, size: int, color: str, ratio: float) -> QPixmap:
    path = Path(__file__).with_name("assets") / f"iris-{name}.svg"
    svg = path.read_bytes().replace(b"#6443d6", color.encode("ascii"))
    result = QPixmap(round(size * ratio), round(size * ratio))
    result.setDevicePixelRatio(ratio)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    QSvgRenderer(QByteArray(svg)).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return result


def icon(
    name: str, *, dark_mode: bool, accent: bool = False, on_accent: bool = False
) -> QIcon:
    """Return a theme-colored icon for a navigation control."""
    return QIcon(
        pixmap(name, 24, dark_mode=dark_mode, accent=accent, on_accent=on_accent)
    )


ASSETS = Path(__file__).with_name("assets")
_STYLE = Template("""
QWidget {
    font-family: 'Segoe UI';
    font-size: 10pt;
    color: $text;
    selection-background-color: $accent;
    selection-color: $on_accent;
}
.QWidget, QScrollArea { background: $sheet; }
QMainWindow, QWidget#surround { background: $surround; }
QFrame#sheet { background: $sheet; border: none; }
QWidget#header, QStatusBar { background: $chrome; }
QWidget#footer { background: $faint; }
QWidget#header { border-bottom: 1px solid $divider; }
QWidget#brandGroup { background: transparent; }
QWidget#footer { border-top: 1px solid $divider; }
QFrame#divider { background: $divider; border: none; min-height: 1px; max-height: 1px; }
QLabel#brand { color: $text; font-size: 12pt; font-weight: 600; }
QWidget#taskHero, QFrame#taskHero { background: $hero; border-bottom: 1px solid $divider; }
QLabel#heading { font-size: 21pt; font-weight: 600; }
QLabel#heroExplanation, QLabel#footerStatus { color: $muted; }
QLabel#sectionTitle, QLabel#resultHeading, QLabel#updateInputHeading { font-size: 13pt; font-weight: 600; }
QLabel#muted, QLabel#sourcePath, QTextEdit#sourcePath, QTextEdit#recoveryGuidance { color: $muted; }
QLabel#sourcePath, QTextEdit#sourcePath { font-family: Consolas; font-size: 9pt; }
QTextEdit#sourcePath, QTextEdit#recoveryGuidance { border: none; background: transparent; padding: 0; }
QTextEdit#sourcePath:focus, QTextEdit#recoveryGuidance:focus, QLabel:focus { background: $selection; }
QTextEdit#findings {
    background: $info;
    border: 1px solid transparent;
    border-left: 3px solid $info_line;
    border-radius: 8px;
    padding: 10px;
}
QTextEdit#findings[severity='warning'] { background: $warning; border-left-color: $warning_line; }
QTextEdit#findings[severity='error'] { background: $error; border-left-color: $error_line; }
QTextEdit#findings:focus { border-top-color: $accent; border-right-color: $accent; border-bottom-color: $accent; }
QPushButton {
    background: $field;
    border: 1px solid $field_border;
    border-radius: 7px;
    padding: 8px 14px;
}
QPushButton:hover:enabled { background: $hover; border-color: $accent; }
QPushButton:focus { border: 2px solid $accent; }
QPushButton:disabled, QLineEdit:disabled, QComboBox:disabled {
    color: $disabled_text;
    background: $disabled;
    border-color: $divider;
}
QPushButton#primary, QPushButton[prominent="true"] { background: $accent; color: $on_accent; border-color: $accent; font-weight: 600; }
QPushButton#primary:hover:enabled, QPushButton[prominent="true"]:hover:enabled { background: $accent_hover; border-color: $accent_hover; }
QPushButton#primary:focus, QPushButton[prominent="true"]:focus { border: 2px solid $text; }
QPushButton#primary:disabled, QPushButton[prominent="true"]:disabled { color: $disabled_text; background: $disabled; border-color: $divider; }
QPushButton#diagnosticDisclosure { border: none; text-align: left; color: $muted; background: transparent; padding-left: 0; }
QPushButton#diagnosticDisclosure:hover:enabled { background: $hover; color: $text; }
QPushButton#diagnosticDisclosure:focus { border: 2px solid $accent; }
QPushButton#diagnosticDisclosure:disabled { color: $disabled_text; }
QPlainTextEdit { background: $field; border: 1px solid $field_border; font-family: Consolas; font-size: 9pt; }
QPlainTextEdit:focus { border: 2px solid $accent; }
QLineEdit, QComboBox { background: $field; border: 1px solid $field_border; border-radius: 7px; padding: 8px; }
QComboBox { padding-right: 32px; }
QLineEdit:hover:enabled, QComboBox:hover:enabled { border-color: $accent; }
QLineEdit:focus, QComboBox:focus { border: 2px solid $accent; }
QComboBox::drop-down { border: none; width: 32px; }
QComboBox::down-arrow { image: url("$assets/chevron-down.svg"); width: 12px; height: 8px; }
QComboBox QAbstractItemView { background: $field; border: 1px solid $field_border; }
QMenu, QToolTip { background: $chrome; color: $text; border: 1px solid $field_border; }
QMenu::item:selected:enabled { background: $accent; color: $on_accent; }
QMenu::item:disabled { color: $disabled_text; }
QLabel#fieldError { color: $error_text; }
QTabBar, QTabBar::tab { background: transparent; }
QTabBar::tab {
    padding: 2px 13px;
    border-bottom: 1px solid transparent;
    color: $muted;
    font-weight: 500;
}
QTabBar::tab:hover:enabled { background: $hover; background-clip: padding; }
QTabBar::tab:selected { padding-bottom: 0; border-bottom: 3px solid $accent; color: $accent; }
QTabBar::tab:selected:focus {
    background: $selection;
    padding-top: 0;
    border-top: 2px solid $accent;
}
QTabBar::tab:disabled:!selected { color: $disabled_text; }
QTabBar#operationTabs[compact="true"]::tab { padding-left: 10px; padding-right: 10px; }
QTabBar#operationTabs[stacked="false"]::tab { min-height: 61px; max-height: 61px; }
QTabBar#operationTabs[stacked="true"]::tab { min-height: 37px; max-height: 37px; }
QCheckBox:disabled { color: $disabled_text; }
QToolButton#appearanceSwitch {
    background: $selection;
    border: 1px solid transparent;
    border-radius: 16px;
    padding: 0;
}
QToolButton#appearanceSwitch:hover { background: $hover; border-color: $accent; }
QToolButton#appearanceSwitch:focus { border: 2px solid $accent; }
QScrollArea { border: none; }
QListWidget#reviewQueue {
    background: $sheet;
    border: 1px solid transparent;
    padding: 3px;
    outline: none;
}
QListWidget#reviewQueue:focus { border-color: $queue_focus; }
QListWidget#reviewQueue::item {
    padding: 10px 3px 10px 7px;
    border-radius: 8px;
}
QListWidget#reviewQueue::item:selected {
    background: $selection;
    color: $accent;
}
QListWidget#reviewQueue::item:hover:!selected { background: $faint; }

QLabel#sourceHint, QTextEdit#destinationPath { color: $muted; }
QTextEdit#destinationPath { background: transparent; border: none; padding: 0; font-family: Consolas; font-size: 9pt; }
QTextEdit#destinationPath:focus { background: $selection; }
QFrame#parentField { background: $field; border: 1px solid $field_border; border-radius: 7px; }
QLineEdit#parentInput { border: none; background: transparent; }
QLineEdit#parentInput:focus { border: 2px solid $accent; }
QPushButton#parentBrowse { border: none; background: transparent; color: $accent; padding: 4px; }
QPushButton#parentBrowse:hover:enabled { background: $selection; }
QPushButton#parentBrowse:focus { border: 2px solid $accent; }
QPushButton#parentBrowse:disabled { background: $disabled; color: $disabled_text; }
QFrame#sourceCard[empty="true"] QPushButton#sourceChoose { background: $accent; color: $on_accent; border-color: $accent; font-weight: 600; }
QFrame#sourceCard[empty="true"] QPushButton#sourceChoose:hover:enabled { background: $accent_hover; border-color: $accent_hover; }
QFrame#sourceCard[empty="true"] QPushButton#sourceChoose:disabled { background: $disabled; color: $disabled_text; border-color: $divider; }
QWidget#sourceSegments { background: $faint; border: 1px solid $divider; border-radius: 8px; }
QToolButton#sourceSegment, QPushButton#sourceSegment { background: transparent; color: $muted; border: 1px solid transparent; border-radius: 5px; padding: 4px 12px; }
QToolButton#sourceSegment:checked, QPushButton#sourceSegment:checked { background: $field; color: $accent; border-color: $divider; font-weight: 600; }
QToolButton#sourceSegment:hover:enabled, QPushButton#sourceSegment:hover:enabled { color: $accent; }
QToolButton#sourceSegment:focus, QPushButton#sourceSegment:focus { border: 2px solid $accent; }
QToolButton#sourceSegment:disabled, QPushButton#sourceSegment:disabled { color: $disabled_text; background: $disabled; border-color: $divider; }
QFrame#sourceCard, QWidget#sourceCard, QWidget#updatePicker, QFrame#updatePicker { background: $field; border: 1px solid $field_border; border-radius: 9px; }
QWidget#updatePicker > .QWidget { background: transparent; }
QFrame#sourceCard[empty="true"], QWidget#sourceCard[empty="true"] { background: $faint; border: 1px dashed $field_border; }
QLabel#sourceIcon, QLabel#updatePickerIcon, QLabel#updatePickerIconFile, QLabel#updatePickerIconFolder { background: $selection; border-radius: 8px; }
QLabel#sourceName, QLabel#updatePickerTitle { font-weight: 600; }
QLabel#updatePickerHint, QLabel#resultSummary, QLabel#resultMetricLabel { color: $muted; }
QPushButton#updateBrowse { background: $accent; color: $on_accent; border-color: $accent; font-weight: 600; }
QPushButton#updateBrowse:hover:enabled { background: $accent_hover; border-color: $accent_hover; }
QPushButton#updateBrowse:disabled { background: $disabled; color: $disabled_text; border-color: $divider; }
QWidget#resultMetrics { background: $faint; border: 1px solid $divider; border-radius: 9px; }
QFrame#resultMetricDivider { background: $divider; border: none; min-width: 1px; max-width: 1px; }
QLabel#resultMetricValue { font-size: 16pt; font-weight: 600; }
QLabel#resultMetricValue[availability="missing"] { font-size: 10pt; color: $muted; }
QWidget#resultStatusPill { background: $success; border-radius: 10px; }
QWidget#resultStatusPill[severity="warning"] { background: $warning; }
QWidget#resultStatusPill[severity="error"] { background: $error; }
QLabel#resultStatus { color: $success_text; background: transparent; font-weight: 600; }
QWidget#resultStatusPill[severity="warning"] QLabel#resultStatus { color: $warning_line; }
QWidget#resultStatusPill[severity="error"] QLabel#resultStatus { color: $error_text; }
QWidget#resultPrompt { background: $faint; border-radius: 9px; }
QLabel#resultPromptText { color: $muted; background: transparent; }
QWidget#warningNotice { background: $warning; border: 1px solid $warning_border; border-radius: 9px; }
QLabel#warningSummary { color: $warning_line; font-weight: 600; }
QPushButton#warningDisclosure, QPushButton#pendingDisclosure { border: none; text-align: left; color: $muted; background: transparent; padding-left: 0; }
QPushButton#warningDisclosure:hover:enabled, QPushButton#pendingDisclosure:hover:enabled { color: $accent; }
QPushButton#warningDisclosure:focus, QPushButton#pendingDisclosure:focus { border: 2px solid $accent; }
QScrollBar:vertical { background: $faint; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: $muted; border-radius: 5px; min-height: 25px; }
QScrollBar::handle:vertical:hover { background: $accent; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: $faint; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: $faint; height: 10px; margin: 0; }
QScrollBar::handle:horizontal { background: $muted; border-radius: 5px; min-width: 25px; }
QScrollBar::handle:horizontal:hover { background: $accent; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: $faint; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
""")


def appearance_stylesheet(*, dark_mode: bool) -> str:
    return _STYLE.substitute(DARK if dark_mode else LIGHT, assets=ASSETS.as_posix())
