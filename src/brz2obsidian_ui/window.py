"""C's compact task sheet, rendering only backend-owned safe facts."""

import os
import sys
from functools import partial
from math import ceil
from pathlib import Path
from string import Template
from time import monotonic

from PySide6.QtCore import QDir, QEvent, QMimeData, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap, QTextOption
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QScrollBar,
    QSizePolicy,
    QStackedWidget,
    QTabBar,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from brz2obsidian.application.contracts import (
    ApiAcquisitionConfig,
    BrzSourceSelection,
    ConfigureApi,
    ConvertCommand,
    InspectCommand,
    ListBrainsCommand,
    LocalApiSourceSelection,
    SelectSource,
    SelectVault,
    SessionSnapshot,
    SetDestination,
    SetSourceKind,
    SimpleCommand,
)
from brz2obsidian.application.operations import validate_vault_name
from brz2obsidian.application.runner import HostRunner
from brz2obsidian.application.transport import Supervisor
from brz2obsidian.application.update_context_contracts import UpdateContextBinding
from brz2obsidian.application.update_history_contracts import HistoryContextBinding
from brz2obsidian_ui.appearance import DARK, LIGHT
from brz2obsidian_ui.platform_actions import CompletionActions, DiagnosticActions
from brz2obsidian_ui.validation import api_configuration
from brz2obsidian_ui.workbench import UpdateWorkbench

EXPLANATIONS = (
    "Convert a BRZ archive into a new Obsidian vault.",
    "Inspect a BRZ archive without creating a vault.",
    "Check an existing vault without changing it.",
)
TITLES = {
    "inspection_clean": "Inspection completed — ready for review",
    "inspection_warnings": "Inspection completed — source warnings",
    "inspection_refused": "Inspection could not continue",
    "brains_listed": "Accessible Brains loaded",
    "brains_refused": "Brain listing was refused",
    "brains_failed": "Brain listing could not complete",
    "inspection_failed": "Inspection could not complete",
    "check_clean": "Check completed — no issues found",
    "check_issues": "Check completed — issues found",
    "check_failed": "Check could not complete",
    "conversion_created": "Vault created",
    "conversion_created_with_warnings": "Vault created with warnings",
    "conversion_refused": "Conversion could not proceed",
    "conversion_failed": "Conversion could not complete",
    "conversion_created_with_error": "Vault created; a follow-up error occurred",
}
CHECK_LABELS = {
    "destination_feasibility": "destination and generated-path feasibility",
    "source_freshness": "source freshness before conversion",
    "publication": "verified vault publication",
    "generated_vault_check": "checking the generated vault",
    "generated_paths": "complete generated-file paths",
    "generated_collisions": "generated-file collisions",
    "manifest_feasibility": "complete manifest feasibility",
    "absolute_path_limit": "final 240 UTF-16-unit absolute paths",
    "write_success": "write success during publication",
}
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
QFrame#sheet { background: $sheet; border: 1px solid $divider; border-radius: 8px; }
QWidget#header, QWidget#footer, QStatusBar { background: $chrome; }
QWidget#header { border-bottom: 1px solid $divider; }
QWidget#footer { border-top: 1px solid $divider; }
QFrame#divider { background: $divider; border: none; min-height: 1px; max-height: 1px; }
QLabel#brand { color: $accent; font-weight: 600; }
QLabel#heading { font-size: 19pt; font-weight: 600; }
QLabel#sectionTitle { font-weight: 600; }
QLabel#muted, QLabel#sourcePath, QTextEdit#sourcePath, QTextEdit#recoveryGuidance { color: $muted; }
QLabel#sourcePath, QTextEdit#sourcePath { font-family: Consolas; font-size: 9pt; }
QTextEdit#sourcePath, QTextEdit#recoveryGuidance { border: none; background: $sheet; padding: 0; }
QTextEdit#sourcePath:focus, QTextEdit#recoveryGuidance:focus, QLabel:focus { background: $selection; }
QTextEdit#findings {
    background: $info;
    border: 1px solid transparent;
    border-left: 3px solid $info_line;
    padding: 12px;
}
QTextEdit#findings[severity='warning'] { background: $warning; border-left-color: $warning_line; }
QTextEdit#findings[severity='error'] { background: $error; border-left-color: $error_line; }
QTextEdit#findings:focus { border-top-color: $accent; border-right-color: $accent; border-bottom-color: $accent; }
QPushButton {
    background: $field;
    border: 1px solid $field_border;
    border-radius: 5px;
    padding: 8px 12px;
}
QPushButton:hover:enabled { background: $hover; border-color: $accent; }
QPushButton:focus { border: 2px solid $accent; }
QPushButton:disabled, QLineEdit:disabled, QComboBox:disabled {
    color: $disabled_text;
    background: $disabled;
    border-color: $divider;
}
QPushButton#primary { background: $accent; color: $on_accent; border-color: $accent; font-weight: 600; }
QPushButton#primary:hover:enabled { background: $accent_hover; border-color: $accent_hover; }
QPushButton#primary:focus { border: 2px solid $text; }
QPushButton#primary:disabled { color: $disabled_text; background: $disabled; border-color: $divider; }
QPushButton#diagnosticDisclosure { border: none; text-align: left; color: $muted; background: transparent; padding-left: 0; }
QPushButton#diagnosticDisclosure:hover:enabled { background: $hover; color: $text; }
QPushButton#diagnosticDisclosure:focus { border: 2px solid $accent; }
QPushButton#diagnosticDisclosure:disabled { color: $disabled_text; }
QPlainTextEdit { background: $field; border: 1px solid $field_border; font-family: Consolas; font-size: 9pt; }
QPlainTextEdit:focus { border: 2px solid $accent; }
QLineEdit, QComboBox { background: $field; border: 1px solid $field_border; border-radius: 4px; padding: 8px; }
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
QTabBar::tab { padding: 12px 13px; border-bottom: 3px solid transparent; color: $muted; }
QTabBar, QTabBar::tab { background: $chrome; }
QTabBar:focus { border: 1px solid $accent; }
QTabBar::tab:hover:enabled { background: $hover; }
QTabBar::tab:selected { border-bottom: 3px solid $accent; color: $accent; font-weight: 600; }
QTabBar::tab:disabled:!selected { color: $disabled_text; }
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
QListWidget#reviewQueue { background: $chrome; border: 2px solid transparent; padding: 2px; }
QListWidget#reviewQueue:focus { border-color: $accent; }
QListWidget#reviewQueue::item {
    /* Leave room for the frame, gutter and accent with a vertical scrollbar. */
    padding: 10px 3px 10px 2px;
    border-left: 3px solid transparent;
    border-radius: 4px;
}
QListWidget#reviewQueue::item:selected {
    background: $selection;
    color: $text;
    border-left-color: $accent;
}
QListWidget#reviewQueue::item:hover:!selected { background: $hover; }
""")


def appearance_stylesheet(*, dark_mode: bool) -> str:
    return _STYLE.substitute(DARK if dark_mode else LIGHT, assets=ASSETS.as_posix())


def label(text="", name=None):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    widget.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextSelectableByMouse
        | Qt.TextInteractionFlag.TextSelectableByKeyboard
    )
    if name:
        widget.setObjectName(name)
    return widget


class PathText(QTextEdit):
    """Exact selectable path text, wrapping within the surrounding task sheet."""

    def __init__(self, text="", name="sourcePath"):
        super().__init__(objectName=name)
        self._text = ""
        self.setReadOnly(True)
        self.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.setAcceptRichText(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWordWrapMode(QTextOption.WrapMode.WrapAnywhere)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.document().setDocumentMargin(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.document().documentLayout().documentSizeChanged.connect(self._fit)
        self.setPlainText(text)
        self._fit()

    def setPlainText(self, text):
        if text != self.toPlainText():
            self._text = text
            super().setPlainText(text)

    def clear(self):
        self.setPlainText("")

    def toPlainText(self):
        # Preserve real paragraph breaks separately from valid filename
        # characters which QTextEdit's convenience conversion normalizes.
        return self._text

    def createMimeDataFromSelection(self):
        data = QMimeData()
        cursor = self.textCursor()
        # Qt cursor positions count UTF-16 units, including supplementary text.
        original = self._text.encode("utf-16-le", errors="surrogatepass")
        selected = original[2 * cursor.selectionStart() : 2 * cursor.selectionEnd()]
        data.setText(selected.decode("utf-16-le", errors="surrogatepass"))
        return data

    def _fit(self, *_):
        height = ceil(self.document().documentLayout().documentSize().height())
        height += self.height() - self.viewport().height()
        if self.height() != height:
            self.setFixedHeight(height)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()


class DestinationFields(QWidget):
    """Presentation-only reflow; field policy stays in the application."""

    def resizeEvent(self, event):
        self.layout().setDirection(
            QBoxLayout.Direction.TopToBottom
            if event.size().width() < 570
            else QBoxLayout.Direction.LeftToRight
        )
        super().resizeEvent(event)


class Footer(QWidget):
    """Keep guidance and current actions readable when horizontal space runs out."""

    def resizeEvent(self, event):
        direction = (
            QBoxLayout.Direction.TopToBottom
            if event.size().width() < 650
            else QBoxLayout.Direction.LeftToRight
        )
        self.layout().setDirection(direction)
        self.actions.setDirection(direction)
        super().resizeEvent(event)


class MainWindow(QMainWindow):
    """Public injected UI seam: submit commands and observe presented snapshot."""

    appearance_changed = Signal(bool)
    close_accepted = Signal()
    prepared = Signal(object)
    diagnostic_page_ready = Signal(object)
    diagnostic_action_ready = Signal(object)
    completion_action_ready = Signal(object)
    carry_ready = Signal(object)
    review_prepared = Signal(object)

    def __init__(
        self,
        supervisor=None,
        interpreter=None,
        source_root=None,
        dialogs=None,
        session=None,
        diagnostic_actions=None,
        completion_actions=None,
        *,
        dark_mode=False,
    ):
        super().__init__()
        self.setWindowTitle("brz2obsidian")
        self.resize(780, 820)
        self.setMinimumSize(440, 470)
        self.snapshot = SessionSnapshot()
        self._name_edited = False
        self.diagnostics_expanded = False
        self._may_close = False
        self._update_close_requested = None
        self._update_background_requested = False
        self._started = None
        self._started_at = {}
        self._result_identity = None
        self._next_offset = None
        self._dialog = None
        self._save_dialog = None
        self._diagnostic_generation = 0
        self._diagnostic_busy = False
        self._diagnostic_focus = None
        self._completion_busy = False
        self._completion_focus = None
        self._focus_revision = 0
        self._focus_tracking = True
        QApplication.instance().focusChanged.connect(self._focus_changed)
        self._pending_form = None
        self._updating_api = False
        self.dialogs = dialogs
        self.diagnostic_actions = diagnostic_actions or DiagnosticActions()
        self.completion_actions = completion_actions or CompletionActions()
        self.prepared.connect(self._present)
        self.carry_ready.connect(self._carried)
        self.review_prepared.connect(self._present_review)
        self.diagnostic_page_ready.connect(self._diagnostic_page)
        self.diagnostic_action_ready.connect(self._diagnostic_finished)
        self.completion_action_ready.connect(self._completion_finished)
        if supervisor is None:
            supervisor = Supervisor(
                Path(interpreter or sys.executable),
                Path(source_root or Path(__file__).parents[1]),
            )
        self.runner = HostRunner(
            supervisor,
            self.prepared.emit,
            self.diagnostic_page_ready.emit,
            session=session,
            on_diagnostic_feedback=self.diagnostic_action_ready.emit,
            on_completion_feedback=self.completion_action_ready.emit,
            on_update_review=self.review_prepared.emit,
        )
        self._build()
        self.appearance_switch.setChecked(dark_mode)
        self.appearance_switch.toggled.connect(self._change_appearance)
        self._apply_appearance(dark_mode)
        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._elapsed)
        self._timer.start()
        self._render()

    def _apply_appearance(self, dark_mode):
        scheme = Qt.ColorScheme.Dark if dark_mode else Qt.ColorScheme.Light
        QApplication.styleHints().setColorScheme(scheme)
        self.setStyleSheet(appearance_stylesheet(dark_mode=dark_mode))
        icon = "appearance-sun.svg" if dark_mode else "appearance-moon.svg"
        action = "Switch to Light mode" if dark_mode else "Switch to Dark mode"
        self.appearance_switch.setIcon(QIcon(str(ASSETS / icon)))
        self.appearance_switch.setAccessibleName(action)
        self.appearance_switch.setToolTip(action)

    def _change_appearance(self, dark_mode):
        scroll_positions = [
            (bar, None if bar.value() == bar.maximum() else bar.value())
            for bar in self.findChildren(QScrollBar)
            if bar.minimum() < bar.maximum()
        ]
        self._apply_appearance(dark_mode)
        QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)
        for bar, position in scroll_positions:
            bar.setValue(bar.maximum() if position is None else position)
        self.appearance_changed.emit(dark_mode)

    def _build(self):
        surround = QWidget(objectName="surround")
        outer = QVBoxLayout(surround)
        outer.setContentsMargins(22, 20, 22, 20)
        sheet = QFrame(objectName="sheet")
        layout = QVBoxLayout(sheet)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        header = QWidget(objectName="header")
        top = QVBoxLayout(header)
        top.setContentsMargins(26, 20, 26, 0)
        brand_row = QHBoxLayout()
        brand_row.addWidget(label("brz2obsidian", "brand"), 1)
        self.appearance_switch = QToolButton(objectName="appearanceSwitch")
        self.appearance_switch.setCheckable(True)
        self.appearance_switch.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.appearance_switch.setFixedSize(32, 32)
        self.appearance_switch.setIconSize(QSize(20, 20))
        self.appearance_switch.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        brand_row.addWidget(self.appearance_switch)
        top.addLayout(brand_row)
        self.heading = label("Convert", "heading")
        self.explanation = label(EXPLANATIONS[0], "muted")
        top.addWidget(self.heading)
        top.addWidget(self.explanation)
        self.tabs = QTabBar()
        self.tabs.setAccessibleName("Operation")
        for title in ("Convert", "Inspect", "Check vault", "Update vault"):
            self.tabs.addTab(title)
        self.tabs.currentChanged.connect(self._render)
        top.addWidget(self.tabs)
        layout.addWidget(header)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(26, 18, 26, 20)
        body.setSpacing(14)
        self.source_heading = label("Source archive", "sectionTitle")
        body.addWidget(self.source_heading)
        self.source_kind = QComboBox()
        self.source_kind.setAccessibleName("Source kind")
        self.source_kind.addItems(["BRZ archive", "TheBrain local API"])
        self.source_kind.currentIndexChanged.connect(self._source_kind_changed)
        body.addWidget(self.source_kind)
        source_row = QHBoxLayout()
        source_icon = QLabel()
        source_icon.setPixmap(QPixmap(str(ASSETS / "archive.svg")))
        source_row.addWidget(source_icon)
        source_text = QVBoxLayout()
        self.source_name = label("Choose a BRZ archive")
        self.source_path = PathText("No archive selected")
        self.source_path.setAccessibleName("Selected archive path")
        source_text.addWidget(self.source_name)
        source_text.addWidget(self.source_path)
        source_row.addLayout(source_text, 1)
        self.choose = QPushButton("Choose…")
        self.choose.setAccessibleName("Choose source archive")
        self.choose.clicked.connect(self.choose_source)
        source_row.addWidget(self.choose)
        body.addLayout(source_row)
        self.api_panel = QWidget()
        api_layout = QVBoxLayout(self.api_panel)
        api_layout.setContentsMargins(0, 0, 0, 0)
        api_layout.addWidget(label("Local API address"))
        self.api_address = QLineEdit(ApiAcquisitionConfig().api_url)
        self.api_address.setAccessibleName("Local API address")
        self.api_address.textChanged.connect(self._api_settings_edited)
        api_layout.addWidget(self.api_address)
        self.api_field_errors = {}
        address_error = label("", "fieldError")
        address_error.setAccessibleName("Local API address error")
        address_error.hide()
        api_layout.addWidget(address_error)
        self.api_field_errors["api_url"] = address_error
        self.api_address.setToolTip(
            "Use the local HTTP(S) address from TheBrain settings, ending in /api, "
            "without credentials, a query or a fragment."
        )
        self.api_help = label(
            "Enable Local API in TheBrain settings and use its current address. Set THE_BRAIN_LOCAL_API_KEY in the launch environment; keys are supplied externally.",
            "muted",
        )
        api_layout.addWidget(self.api_help)
        self.api_refresh = QPushButton("Refresh Brains")
        self.api_refresh.setAccessibleName("Refresh accessible Brains")
        self.api_refresh.clicked.connect(lambda: self.submit(ListBrainsCommand()))
        api_layout.addWidget(self.api_refresh)
        self.api_brains = QComboBox()
        self.api_brains.setAccessibleName("Accessible Brains")
        self.api_brains.view().setTextElideMode(Qt.TextElideMode.ElideRight)
        self.api_brains.setMinimumContentsLength(12)
        self.api_brains.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.api_brains.currentIndexChanged.connect(self._api_brain_chosen)
        api_layout.addWidget(self.api_brains)
        self.api_status = label("", "muted")
        self.api_status.setAccessibleName("API connection status")
        api_layout.addWidget(self.api_status)
        self.api_advanced_toggle = QPushButton(
            "▸ Advanced API limits", objectName="diagnosticDisclosure"
        )
        self.api_advanced_toggle.setAccessibleName("Advanced API limits")
        self.api_advanced_toggle.setCheckable(True)
        self.api_advanced = QWidget()
        advanced_layout = QVBoxLayout(self.api_advanced)
        advanced_layout.setContentsMargins(0, 0, 0, 0)
        self.api_search_fields = {}
        for key, title, default in (
            ("search_initial_results", "Initial result limit", "5000"),
            ("search_timeout", "Total search seconds", "300"),
            ("search_max_response_bytes", "Maximum search response bytes", "128000000"),
            ("search_max_results", "Maximum results (blank disables ceiling)", ""),
            ("max_total_capture_bytes", "Maximum total capture bytes", "1000000000"),
        ):
            advanced_layout.addWidget(label(title))
            field = QLineEdit(default)
            field.setAccessibleName(title)
            field.textChanged.connect(self._api_settings_edited)
            self.api_search_fields[key] = field
            advanced_layout.addWidget(field)
            error = label("", "fieldError")
            error.setAccessibleName(title + " error")
            error.hide()
            advanced_layout.addWidget(error)
            self.api_field_errors[key] = error
            field.setToolTip(
                "Enter 0.001–86,400 seconds, with up to three decimal places."
                if key == "search_timeout"
                else "Enter 1–9,223,372,036,854,775,807 bytes."
                if key in ("search_max_response_bytes", "max_total_capture_bytes")
                else "Enter 1–2,147,483,647, or leave blank to disable the ceiling."
                if key == "search_max_results"
                else "Enter 1–2,147,483,647."
            )
            if key == "max_total_capture_bytes":
                advanced_layout.addWidget(
                    label(
                        "Default: 1,000,000,000 bytes (1 GB decimal). Choose a finite "
                        "larger limit with headroom for API responses and stored payloads. "
                        "Other read limits still apply. Later vault review also needs "
                        "memory and disk space.",
                        "muted",
                    )
                )
        self.api_advanced_toggle.toggled.connect(self._api_advanced_changed)
        self.api_advanced.hide()
        api_layout.addWidget(self.api_advanced_toggle)
        api_layout.addWidget(self.api_advanced)
        self.api_consistency = label(
            "API acquisition reads several requests over time and is not an atomic snapshot. Inspection acquires and releases a captured copy. Conversion acquires again, repeats the cost and requires another review if content or compatibility changed. Capture verification checks the captured copy, not an unchanged live Brain.",
            "muted",
        )
        api_layout.addWidget(self.api_consistency)
        body.addWidget(self.api_panel)
        self.vault_error = label("", "fieldError")
        self.vault_error.setAccessibleName("Vault folder error")
        body.addWidget(self.vault_error)
        divider = QFrame(objectName="divider")
        divider.setFrameShape(QFrame.Shape.HLine)
        body.addWidget(divider)
        body.addWidget(label("Findings", "sectionTitle"))
        self.findings = PathText(
            "Your inspection findings will appear here.", "findings"
        )
        self.findings.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.findings.setAccessibleName("Inspection findings")
        body.addWidget(self.findings)
        self.recovery_status = PathText(name="recoveryGuidance")
        self.recovery_status.setAccessibleName("Conversion recovery guidance")
        body.addWidget(self.recovery_status)
        self.counts = label("", "muted")
        body.addWidget(self.counts)
        self.pending = label("", "muted")
        body.addWidget(self.pending)
        self.disclosure = QPushButton(
            "▸ Diagnostic details", objectName="diagnosticDisclosure"
        )
        self.disclosure.setCheckable(True)
        self.disclosure.setAccessibleName("Diagnostic details")
        self.disclosure.toggled.connect(self._disclose)
        body.addWidget(self.disclosure)
        self.diagnostic_container = QWidget()
        details = QVBoxLayout(self.diagnostic_container)
        details.setContentsMargins(0, 0, 0, 0)
        self.diagnostic_text = QPlainTextEdit()
        self.diagnostic_text.setReadOnly(True)
        self.diagnostic_text.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.diagnostic_text.setAccessibleName("Diagnostic report page")
        self.diagnostic_text.setMinimumHeight(180)
        details.addWidget(self.diagnostic_text)
        self.next_page = QPushButton("Next diagnostic page")
        self.next_page.clicked.connect(
            lambda: self.runner.request_diagnostic_page(
                self._next_offset or 0, self._diagnostic_generation
            )
        )
        details.addWidget(self.next_page)
        actions = QHBoxLayout()
        self.copy = QPushButton("Copy details")
        self.save = QPushButton("Save diagnostic report")
        self.copy.clicked.connect(self.copy_details)
        self.save.clicked.connect(self.save_diagnostic_report)
        for button in (self.copy, self.save):
            button.setEnabled(False)
            button.setAccessibleName(button.text())
            actions.addWidget(button)
        actions.addStretch()
        details.addLayout(actions)
        self.diagnostic_feedback = label("", "muted")
        self.diagnostic_feedback.setAccessibleName("Diagnostic action feedback")
        details.addWidget(self.diagnostic_feedback)
        self.diagnostic_path = PathText()
        self.diagnostic_path.setAccessibleName("Diagnostic save target")
        details.addWidget(self.diagnostic_path)
        body.addWidget(self.diagnostic_container)
        self.diagnostic_container.hide()
        self.destination_form = QWidget()
        destination = QVBoxLayout(self.destination_form)
        destination.setContentsMargins(0, 0, 0, 0)
        divider = QFrame(objectName="divider")
        divider.setFrameShape(QFrame.Shape.HLine)
        destination.addWidget(divider)
        destination.addWidget(label("Destination", "sectionTitle"))
        self.destination_fields = DestinationFields()
        self.destination_fields.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        fields = QHBoxLayout(self.destination_fields)
        fields.setContentsMargins(0, 0, 0, 0)
        fields.setSpacing(18)
        parent_column = QWidget()
        parent = QVBoxLayout(parent_column)
        parent.setContentsMargins(0, 0, 0, 0)
        parent.setAlignment(Qt.AlignmentFlag.AlignTop)
        parent_title = label("Output parent folder")
        self.parent_path = QLineEdit()
        self.parent_path.setReadOnly(True)
        self.parent_path.setAccessibleName("Output parent folder")
        self.parent_path.setPlaceholderText("Choose a folder")
        parent_title.setBuddy(self.parent_path)
        parent.addWidget(parent_title)
        parent_row = QHBoxLayout()
        parent_row.addWidget(self.parent_path, 1)
        self.choose_parent_button = QPushButton("Choose…")
        self.choose_parent_button.setAccessibleName("Choose output parent folder")
        self.choose_parent_button.clicked.connect(self.choose_parent)
        parent_row.addWidget(self.choose_parent_button)
        parent.addLayout(parent_row)
        self.parent_error = label("", "fieldError")
        self.parent_error.setAccessibleName("Output parent folder error")
        parent.addWidget(self.parent_error)
        name_column = QWidget()
        name_layout = QVBoxLayout(name_column)
        name_layout.setContentsMargins(0, 0, 0, 0)
        name_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        name_title = label("Vault name")
        self.vault_name = QLineEdit()
        self.vault_name.setAccessibleName("Vault name")
        self.vault_name.textEdited.connect(self._destination_name_edited)
        name_title.setBuddy(self.vault_name)
        name_layout.addWidget(name_title)
        name_layout.addWidget(self.vault_name)
        self.name_error = label("", "fieldError")
        self.name_error.setAccessibleName("Vault name error")
        name_layout.addWidget(self.name_error)
        fields.addWidget(parent_column, 3)
        fields.addWidget(name_column, 2)
        destination.addWidget(self.destination_fields)
        destination.addWidget(label("Complete destination path", "muted"))
        self.destination_path = PathText("Complete path unavailable")
        self.destination_path.setAccessibleName("Complete destination path")
        destination.addWidget(self.destination_path)
        self.destination_error = label("", "fieldError")
        self.destination_error.setAccessibleName("Destination error")
        destination.addWidget(self.destination_error)
        self.validation_status = label("Choose an output parent folder.", "muted")
        self.validation_status.setAccessibleName("Destination validation status")
        destination.addWidget(self.validation_status)
        self.destination_details_toggle = QPushButton(
            "▸ Destination details", objectName="diagnosticDisclosure"
        )
        self.destination_details_toggle.setAccessibleName("Destination details")
        self.destination_details_toggle.setCheckable(True)
        destination.addWidget(self.destination_details_toggle)
        self.destination_details = label(
            "Use one nonblank Windows folder name without reserved device names, "
            "invalid characters, or a trailing dot or space. Choose an existing, "
            "readable parent folder using its full path.\n"
            "The destination must be new or empty. Existing contents are never removed. "
            "Folder redirects include symbolic links and Windows reparse points.\n"
            "This is a preliminary check; no folder is reserved. Generated paths, "
            "collisions, manifest and final 240 UTF-16-unit paths remain pending; "
            "write success is checked during publication.",
            "muted",
        )
        self.destination_details.setAccessibleName("Destination validation details")
        self.destination_details.hide()
        self.destination_details_toggle.toggled.connect(
            self._destination_details_changed
        )
        destination.addWidget(self.destination_details)
        body.addWidget(self.destination_form)
        self.published_panel = QWidget()
        published = QVBoxLayout(self.published_panel)
        published.setContentsMargins(0, 0, 0, 0)
        divider = QFrame(objectName="divider")
        divider.setFrameShape(QFrame.Shape.HLine)
        published.addWidget(divider)
        published.addWidget(label("Published vault", "sectionTitle"))
        self.published_path = PathText()
        self.published_path.setAccessibleName("Published vault path")
        published.addWidget(self.published_path)
        published.addWidget(
            label(
                "Publication was verified. No vault check or external application is started automatically.",
                "muted",
            )
        )
        self.completion_buttons = DestinationFields()
        buttons = QBoxLayout(QBoxLayout.Direction.LeftToRight, self.completion_buttons)
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(7)
        self.completion_buttons.setStyleSheet(
            "QPushButton { font-size: 9pt; padding: 6px 8px; }"
        )
        self.open_buttons = {}
        for action, text in (
            ("open_folder", "Open folder"),
            ("open_migration_report", "Open migration report"),
            ("open_in_obsidian", "Open in Obsidian"),
        ):
            button = QPushButton(text)
            button.setAccessibleName(text)
            button.clicked.connect(
                lambda _checked=False, action=action: self._open_completion(action)
            )
            self.open_buttons[action] = button
            buttons.addWidget(button)
        self.published_check = QPushButton("Check vault")
        self.published_check.setAccessibleName("Check published vault")
        self.published_check.clicked.connect(self._check_published)
        buttons.addWidget(self.published_check)
        published.addWidget(self.completion_buttons)
        published.addWidget(
            label(
                "Open in Obsidian requests Obsidian's vault manager. In Obsidian, choose Open folder as vault and select the published vault folder using the path above.",
                "muted",
            )
        )
        self.completion_feedback = label("", "muted")
        self.completion_feedback.setAccessibleName("Completion action feedback")
        self.completion_path = PathText()
        self.completion_path.setAccessibleName("Completion action path")
        published.addWidget(self.completion_feedback)
        published.addWidget(self.completion_path)
        body.addWidget(self.published_panel)
        body.addStretch()
        scroll.setWidget(content)
        self.operation_pages = QStackedWidget()
        self.operation_pages.addWidget(scroll)
        self.workbench = UpdateWorkbench(
            self.runner.submit_update,
            select=self.runner.select_update,
            pick_source=lambda callback, field="source": self._choose_update_path(
                field, callback
            ),
            pick_vault=lambda callback, field="vault": self._choose_update_path(
                field, callback
            ),
            path_widget=PathText,
        )
        self.operation_pages.addWidget(self.workbench)
        self.workbench.availability_changed.connect(self._render)
        self.workbench.close_choice.connect(self._review_close_choice)
        layout.addWidget(self.operation_pages, 1)
        footer = Footer(objectName="footer")
        footer.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        foot = QHBoxLayout(footer)
        foot.setContentsMargins(26, 15, 26, 15)
        self.guidance = label("Nothing is written during inspection.", "muted")
        foot.addWidget(self.guidance, 1)
        actions = QHBoxLayout()
        actions.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        footer.actions = actions
        foot.addLayout(actions)
        self.activity = QProgressBar()
        self.activity.setRange(0, 0)
        self.activity.setFixedWidth(60)
        self.activity.setAccessibleName("Operation in progress")
        actions.addWidget(self.activity)
        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.close)
        actions.addWidget(self.close_button)
        self.recovery = QPushButton("Start another conversion")
        self.recovery.setAccessibleName("Start another conversion")
        self.recovery.clicked.connect(self._recovery_action)
        actions.addWidget(self.recovery)
        self.primary = QPushButton("Inspect archive", objectName="primary")
        self.primary.setAccessibleName("Inspect archive")
        self.primary.clicked.connect(self._primary_action)
        actions.addWidget(self.primary)
        layout.addWidget(footer)
        outer.addWidget(sheet)
        self.setCentralWidget(surround)
        QWidget.setTabOrder(self.choose, self.disclosure)
        QWidget.setTabOrder(self.disclosure, self.diagnostic_text)
        QWidget.setTabOrder(self.diagnostic_text, self.next_page)
        QWidget.setTabOrder(self.next_page, self.copy)
        QWidget.setTabOrder(self.copy, self.save)
        QWidget.setTabOrder(self.save, self.parent_path)
        QWidget.setTabOrder(self.parent_path, self.choose_parent_button)
        QWidget.setTabOrder(self.choose_parent_button, self.vault_name)
        preceding = self.vault_name
        for button in (*self.open_buttons.values(), self.published_check):
            QWidget.setTabOrder(preceding, button)
            preceding = button
        QWidget.setTabOrder(preceding, self.close_button)
        QWidget.setTabOrder(self.close_button, self.recovery)
        QWidget.setTabOrder(self.recovery, self.primary)

    def submit(self, command):
        self.runner.submit(command)

    def _source_kind_changed(self, index):
        if not self._updating_api:
            self.submit(SetSourceKind(kind="local-api" if index == 1 else "brz"))

    def _api_advanced_changed(self, expanded):
        if not expanded and any(
            widget.text()
            for key, widget in self.api_field_errors.items()
            if key != "api_url"
        ):
            self.api_advanced_toggle.setChecked(True)
            return
        self.api_advanced.setVisible(expanded)
        self.api_advanced_toggle.setText(
            ("▾" if expanded else "▸") + " Advanced API limits"
        )

    def _destination_details_changed(self, expanded):
        self.destination_details.setVisible(expanded)
        self.destination_details_toggle.setText(
            ("▾" if expanded else "▸") + " Destination details"
        )

    def _api_settings_edited(self, *_):
        if self._updating_api or self.source_kind.currentIndex() != 1:
            return
        config, errors = api_configuration(
            self.snapshot.api_config or ApiAcquisitionConfig(),
            {
                "api_url": self.api_address.text(),
                **{key: field.text() for key, field in self.api_search_fields.items()},
            },
        )
        for key, widget in self.api_field_errors.items():
            widget.setText(errors.get(key, ""))
            widget.setVisible(key in errors)
        if any(key != "api_url" for key in errors):
            self.api_advanced_toggle.setChecked(True)
        self.submit(ConfigureApi(config=config))

    def _api_brain_chosen(self, index):
        if self._updating_api or index < 1 or self.snapshot.api_config is None:
            return
        brain_id = self.api_brains.itemData(index)
        self.submit(
            SelectSource(
                source_selection=LocalApiSourceSelection(
                    brain_id=brain_id, config=self.snapshot.api_config
                )
            )
        )

    def _render_api(self, mode, locked):
        api = mode != 2 and self.snapshot.source_kind == "local-api"
        busy = bool(
            self.snapshot.active_request_id or self.snapshot.close_pending or locked
        )
        self._updating_api = True
        self.source_kind.setCurrentIndex(
            1 if self.snapshot.source_kind == "local-api" else 0
        )
        self.source_kind.setVisible(mode != 2)
        self.source_kind.setEnabled(not busy)
        self.api_panel.setVisible(api)
        self.api_panel.setEnabled(not busy)
        self.choose.setVisible(not api)
        if api:
            self.source_heading.setText("Source Brain")
            self.explanation.setText(
                "Convert a local API Brain into a new Obsidian vault."
                if mode == 0
                else "Inspect a local API Brain without creating a vault."
            )
            self.api_refresh.setEnabled("list_brains" in self.snapshot.allowed_actions)
            self.api_brains.clear()
            self.api_brains.addItem("Choose a Brain…", None)
            self.api_brains.model().item(0).setEnabled(False)
            selected = self.snapshot.source_selection
            selected_id = (
                selected.brain_id
                if isinstance(selected, LocalApiSourceSelection)
                else None
            )
            selected_name = None
            for brain in self.snapshot.brains:
                self.api_brains.addItem(
                    brain.brain_id + " — " + brain.name, brain.brain_id
                )
                if brain.brain_id == selected_id:
                    self.api_brains.setCurrentIndex(self.api_brains.count() - 1)
                    selected_name = brain.name
            # Keep complete identities before the elided name, including the
            # popup's scrollbar/margins at the task sheet's minimum width.
            identity_width = max(
                (
                    self.api_brains.view().fontMetrics().horizontalAdvance(b.brain_id)
                    for b in self.snapshot.brains
                ),
                default=0,
            )
            self.api_brains.view().setMinimumWidth(
                min(self.screen().availableGeometry().width(), identity_width + 48)
            )
            self.source_name.setText(selected_name or "Choose an accessible Brain")
            self.source_path.setPlainText(selected_id or "No Brain selected")
            self.source_path.setAccessibleName("Selected Brain ID")
            self.api_status.setText(
                {
                    "idle": "Refresh accessible Brains, then choose one explicitly.",
                    "loading": "Loading accessible Brains…",
                    "ready": "Choose a Brain by name and stable ID.",
                    "empty": "No accessible Brains were returned. Check TheBrain and refresh again.",
                    "failed": "Connection failed or listing was refused. Review the guidance and refresh to retry.",
                }[self.snapshot.brain_list_status]
            )
            self.api_brains.setEnabled(
                self.snapshot.brain_list_status == "ready" and not busy
            )
            if self.primary.text() == "Inspect archive":
                self.primary.setText("Inspect Brain")
            elif self.primary.text() == "Convert this archive":
                self.primary.setText("Convert this Brain")
            self.primary.setAccessibleName(self.primary.text())
            if not self.snapshot.result and not self.snapshot.active_request_id:
                self.findings.setPlainText(
                    "Inspect the selected Brain to see its planned contents. Nothing is written during inspection."
                )
        self._updating_api = False

    def _focus_changed(self, previous, current):
        self._focus_revision += 1

    def _open_completion(self, action):
        if self._completion_busy:
            return
        origin = self.open_buttons[action]
        return_focus = origin.hasFocus()
        self._completion_busy = True
        self.completion_feedback.setText("Requesting open action…")
        self.completion_path.clear()
        perform = {
            "open_folder": self.completion_actions.open_folder,
            "open_migration_report": self.completion_actions.open_report,
            "open_in_obsidian": self.completion_actions.open_in_obsidian,
        }[action]
        self.runner.request_completion_action(
            action,
            self._diagnostic_generation,
            lambda target, admit: perform(target.path, admit=admit),
        )
        self._render()
        # Disabling the origin lets Qt advance focus. Restore it only if the
        # user leaves that automatic focus unchanged while dispatch is pending.
        self._completion_focus = (
            (origin, self._focus_revision) if return_focus else None
        )

    def _check_published(self):
        self.runner.request_published_check(self._diagnostic_generation)
        self.tabs.setCurrentIndex(2)

    def _completion_finished(self, feedback):
        if feedback.generation != self._diagnostic_generation:
            return
        self._completion_busy = False
        return_focus = self._completion_focus
        self._completion_focus = None
        self.completion_feedback.setText(feedback.message)
        self.completion_path.setPlainText(feedback.path or "")
        self._render()
        if (
            return_focus is not None
            and return_focus[1] == self._focus_revision
            and return_focus[0].isVisible()
            and return_focus[0].isEnabled()
        ):
            return_focus[0].setFocus()

    def _recovery_action(self):
        if (
            self.tabs.currentIndex() == 0
            and "start_another_conversion" in self.snapshot.allowed_actions
        ):
            self.submit(SimpleCommand(command="start_another_conversion"))
        elif (
            self.tabs.currentIndex() == 0
            and "review_destination" in self.snapshot.allowed_actions
        ):
            self.submit(SimpleCommand(command="acknowledge_destination_review"))
        elif "retry" in self.snapshot.allowed_actions:
            command = {
                "inspect": InspectCommand(),
                "convert_reviewed": ConvertCommand(),
                "check_vault": SimpleCommand(command="check_vault"),
            }.get(self.snapshot.retry_operation)
            if command is not None:
                self.submit(command)

    def _undo_footer(self, state):
        if (
            state is None
            or not isinstance(state.binding, HistoryContextBinding)
            or state.binding.proposal_id is None
            or state.reply is None
            or state.reply.binding != state.binding
            or state.reply.history_action is None
            or state.reply.history_action.kind != "undo"
        ):
            return False, False
        return True, bool(
            state.ready
            and not self.workbench.busy
            and state.reply.history_action.ready
            and "execute_history" in state.next_actions
        )

    def _primary_action(self):
        if self.tabs.currentIndex() == 3:
            state = self.workbench.snapshot
            _, undo_ready = self._undo_footer(state)
            if undo_ready:
                self.primary.setEnabled(False)
                self.runner.submit_update(
                    {"command": "execute_history", "binding": state.binding}
                )
            elif (
                state is not None
                and isinstance(state.binding, UpdateContextBinding)
                and state.ready
                and not self.workbench.busy
                and "apply_update" in state.next_actions
            ):
                self.primary.setEnabled(False)
                self.runner.submit_update(
                    {"command": "apply", "binding": state.binding}
                )
            return
        if (
            self.tabs.currentIndex() == 1
            and "convert_this_archive" in self.snapshot.allowed_actions
        ):
            revision = self.snapshot.revision
            self.runner.submit_if_current(
                SimpleCommand(command="carry_inspection_to_convert"),
                revision,
                on_complete=lambda update: self.carry_ready.emit((update, revision)),
            )
            return
        self.submit(
            SimpleCommand(command="check_vault")
            if self.tabs.currentIndex() == 2
            else ConvertCommand(
                proceed_with_warnings="convert_with_warnings"
                in self.snapshot.allowed_actions
            )
            if self.tabs.currentIndex() == 0 and self.snapshot.conversion_primary_action
            else InspectCommand()
        )

    def _carried(self, completion):
        update, revision = completion
        if (
            update.snapshot.revision == revision
            and self.snapshot == update.snapshot
            and "convert_this_archive" in update.snapshot.allowed_actions
        ):
            self.tabs.setCurrentIndex(0)
            self.primary.setFocus()

    def _choose_update_path(self, field, callback):
        def selected_path(path):
            if path and Path(path).is_absolute():
                path = str(Path(path).absolute())
            callback(path)

        if self.dialogs is not None:
            (
                self.dialogs.choose_source
                if field in ("source", "original_source")
                else self.dialogs.choose_vault
            )(selected_path)
            return
        if self._dialog is not None:
            return
        origin = QApplication.focusWidget()
        source = field in ("source", "original_source")
        dialog = QFileDialog(
            self,
            "Choose original BRZ evidence"
            if field == "original_source"
            else "Choose incoming BRZ"
            if source
            else "Choose complete history copy"
            if field == "history_copy"
            else "Choose update vault",
        )
        selected = getattr(self.workbench, field)
        initial = str(Path(selected).parent) if selected and source else selected
        if initial or os.environ.get("USERPROFILE"):
            dialog.setDirectory(initial or os.environ["USERPROFILE"])
        if source:
            dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
            dialog.setNameFilters(
                ["BRZ archives (*.brz *.BRZ *.[bB][rR][zZ])", "All files (*)"]
            )
        else:
            dialog.setFileMode(QFileDialog.FileMode.Directory)
            dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        dialog.fileSelected.connect(selected_path)

        def finished(_):
            if self._dialog is dialog:
                self._dialog = None
            dialog.deleteLater()
            if origin is not None and origin.isVisible() and origin.isEnabled():
                origin.setFocus()

        dialog.finished.connect(finished)
        self._dialog = dialog
        dialog.open()

    def choose_source(self):
        if self.tabs.currentIndex() == 2:
            self.choose_vault()
            return
        if self.dialogs is not None:
            self.dialogs.choose_source(self.source_selected)
            return
        dialog = QFileDialog(self, "Choose BRZ archive")
        initial_directory = (
            str(Path(self.snapshot.source).parent)
            if self.snapshot.source
            else os.environ.get("USERPROFILE")
        )
        if initial_directory:
            dialog.setDirectory(initial_directory)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        dialog.setNameFilters(
            ["BRZ archives (*.brz *.BRZ *.[bB][rR][zZ])", "All files (*)"]
        )
        dialog.fileSelected.connect(self.source_selected)
        dialog.finished.connect(self._picker_finished)
        self._dialog = dialog
        dialog.open()

    def choose_vault(self):
        if self.dialogs is not None:
            self.dialogs.choose_vault(self.vault_selected)
            return
        dialog = QFileDialog(self, "Choose vault folder")
        initial_directory = self.snapshot.vault or os.environ.get("USERPROFILE")
        if initial_directory:
            dialog.setDirectory(initial_directory)
        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        dialog.fileSelected.connect(self.vault_selected)
        dialog.finished.connect(self._picker_finished)
        self._dialog = dialog
        dialog.open()

    def vault_selected(self, path_or_null):
        """Asynchronous native folder callback; cancellation retains the result."""
        if path_or_null:
            self.submit(SelectVault(path_or_null=str(path_or_null)))

    def source_selected(self, path_or_null):
        """Asynchronous picker callback; cancellation preserves current state."""
        if path_or_null:
            self.submit(
                SelectSource(
                    source_selection=BrzSourceSelection(path=str(path_or_null))
                )
            )

    def _picker_finished(self, _):
        if self._dialog is not None:
            self._dialog.deleteLater()
            self._dialog = None
        self.choose.setFocus()

    def choose_parent(self):
        if self.dialogs is not None:
            self.dialogs.choose_parent(self.parent_selected)
            return
        dialog = QFileDialog(self, "Choose output parent folder")
        initial_directory = self.snapshot.parent or os.environ.get("USERPROFILE")
        if initial_directory:
            dialog.setDirectory(initial_directory)
        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        dialog.fileSelected.connect(self.parent_selected)
        dialog.finished.connect(self._parent_picker_finished)
        self._dialog = dialog
        dialog.open()

    def parent_selected(self, path_or_null):
        if path_or_null:
            self._destination_edited(str(path_or_null), self.vault_name.text())
        self.choose_parent_button.setFocus()

    def _parent_picker_finished(self, _):
        if self._dialog is not None:
            self._dialog.deleteLater()
            self._dialog = None
        self.choose_parent_button.setFocus()

    def _destination_name_edited(self, text):
        self._name_edited = True
        parent = self._pending_form[0] if self._pending_form else self.snapshot.parent
        self._destination_edited(parent, text)

    def _destination_edited(self, parent, name):
        self._pending_form = (parent, name)
        self.submit(SetDestination(parent_or_null=parent, vault_name=name))
        self._render()

    def _disclose(self, expanded):
        self.diagnostics_expanded = expanded
        self.disclosure.setText(
            "▾ Diagnostic details" if expanded else "▸ Diagnostic details"
        )
        self.diagnostic_container.setVisible(expanded)

    def copy_details(self):
        return_focus = self.copy.hasFocus()
        self._diagnostic_busy = True
        self.diagnostic_path.clear()
        self.diagnostic_feedback.setText("Copying diagnostic details…")
        perform = partial(
            self.diagnostic_actions.copy_report, owner_window=int(self.winId())
        )
        self.runner.request_diagnostic_export(
            "copy_details", self._diagnostic_generation, perform
        )
        self._render()
        self._diagnostic_focus = (
            (self.copy, self._focus_revision) if return_focus else None
        )

    def save_diagnostic_report(self):
        generation = self._diagnostic_generation
        self._diagnostic_busy = True
        self.diagnostic_path.clear()
        self.diagnostic_feedback.clear()
        self._render()
        callback = partial(self.diagnostic_save_selected, generation)
        if self.dialogs is not None:
            self.dialogs.save_report(callback)
            return
        dialog = QFileDialog(self, "Save diagnostic report", QDir.homePath())
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setFileMode(QFileDialog.FileMode.AnyFile)
        dialog.setNameFilter("Text reports (*.txt)")
        dialog.setDefaultSuffix("txt")
        dialog.selectFile("brz2obsidian-diagnostic-report.txt")
        dialog.fileSelected.connect(callback)
        dialog.finished.connect(partial(self._save_picker_finished, generation, dialog))
        self._save_dialog = dialog
        dialog.open()

    def diagnostic_save_selected(self, generation, path_or_null):
        """Dialog retains only host report identity, never its old safe payload."""
        if generation != self._diagnostic_generation:
            return
        self._diagnostic_busy = False
        if path_or_null:
            self._diagnostic_busy = True
            self.diagnostic_feedback.setText("Saving diagnostic report…")
            perform = partial(
                self.diagnostic_actions.save_report, destination=str(path_or_null)
            )
            self.runner.request_diagnostic_export(
                "save_diagnostic_report",
                generation,
                perform,
                failure_path=str(path_or_null),
            )
        elif generation == self._diagnostic_generation:
            self.diagnostic_path.clear()
            self.diagnostic_feedback.setText("Diagnostic report save canceled.")
        self._render()
        self.save.setFocus()
        self._diagnostic_focus = (
            (self.save, self._focus_revision) if path_or_null else None
        )

    def _save_picker_finished(self, generation, dialog, accepted):
        if not accepted:
            self.diagnostic_save_selected(generation, None)
        dialog.deleteLater()
        if self._save_dialog is dialog:
            self._save_dialog = None
        if generation == self._diagnostic_generation:
            self.save.setFocus()
            if self._diagnostic_busy:
                self._diagnostic_focus = (self.save, self._focus_revision)

    def _diagnostic_finished(self, feedback):
        if feedback.generation != self._diagnostic_generation:
            return
        self._diagnostic_busy = False
        return_focus = self._diagnostic_focus
        self._diagnostic_focus = None
        self.diagnostic_feedback.setText(feedback.message)
        self.diagnostic_path.setPlainText(feedback.path or "")
        self._render()
        if (
            return_focus is not None
            and return_focus[1] == self._focus_revision
            and return_focus[0].isVisible()
            and return_focus[0].isEnabled()
        ):
            return_focus[0].setFocus()

    def _diagnostic_page(self, prepared):
        if prepared.generation == self._diagnostic_generation:
            self._show_page(prepared.page)

    def _present(self, prepared):
        previous = self.snapshot
        self.snapshot = prepared.update.snapshot
        if self.snapshot.source != previous.source:
            self._name_edited = False
        if self._diagnostic_generation != prepared.diagnostic_generation:
            self._diagnostic_generation = prepared.diagnostic_generation
            self._diagnostic_busy = False
            self._diagnostic_focus = None
            self._completion_busy = False
            self._completion_focus = None
            self.completion_feedback.clear()
            self.completion_path.clear()
            self.diagnostic_feedback.clear()
            self.diagnostic_path.clear()
            self.disclosure.setChecked(False)
            self._show_page(prepared.diagnostics)
        if self.snapshot.source != previous.source or self._pending_form == (
            self.snapshot.parent,
            self.snapshot.vault_name,
        ):
            self._pending_form = None
        active = self.snapshot.active_request_id or self.snapshot.validation_request_id
        active_ids = {
            self.snapshot.active_request_id,
            self.snapshot.validation_request_id,
        } - {None}
        self._started_at = {
            identity: started
            for identity, started in self._started_at.items()
            if identity in active_ids
        }
        for identity in active_ids:
            if identity not in self._started_at:
                self._started_at[identity] = monotonic()
        self._started = self._started_at.get(active)
        if (
            self.snapshot.result is not previous.result
            or self.snapshot.feedback
            and not self.snapshot.active_request_id
        ):
            self._show_page(prepared.diagnostics)
        self._render()
        if any(effect.effect == "close_window" for effect in prepared.update.effects):
            if self._save_dialog is not None:
                self._save_dialog.reject()
            self._may_close = True
            self.close()

    def _show_page(self, page):
        self.diagnostic_text.setPlainText(page.text)
        self._next_offset = page.next_offset
        self.next_page.setVisible(page.next_offset is not None)

    def _render_review_tab(self):
        state = self.workbench.snapshot
        undo_visible, undo_ready = self._undo_footer(state)
        source_review = state is not None and isinstance(
            state.binding, UpdateContextBinding
        )
        self.primary.setVisible(source_review or undo_visible)
        self.primary.setText(
            "Execute reviewed undo" if undo_visible else "Apply update"
        )
        self.primary.setAccessibleName(self.primary.text())
        self.primary.setEnabled(
            undo_ready
            or source_review
            and state.ready
            and not self.workbench.busy
            and "apply_update" in state.next_actions
        )
        self.heading.setText("Review incoming update")
        self.explanation.setText("Review the proposal and your decisions.")
        self.guidance.setText(self.workbench.status_text)
        if (
            state is not None
            and not state.active_request_id
            and state.reply is not None
            and state.reply.operation is not None
        ):
            self.guidance.setText(state.reply.operation.message)
        active = bool(state and state.active_request_id)
        self.activity.setAccessibleName("Update operation progress")
        self.activity.setVisible(active)
        progress = state.progress.value if active and state.progress else None
        if (
            progress
            and progress.total_units is not None
            and progress.completed_units is not None
        ):
            self.activity.setRange(0, progress.total_units)
            self.activity.setValue(progress.completed_units)
        else:
            self.activity.setRange(0, 0)
        self.tabs.setEnabled(not (active or self.snapshot.active_request_id))
        self.workbench.setEnabled(not self.snapshot.active_request_id)

    def _render_operation_results(self, mode):
        result = self.snapshot.result
        self.vault_error.setText(
            "\n".join(
                error.message
                for error in result.field_errors
                if error.field == "vault" and error not in result.findings
            )
            if mode == 2 and result is not None and result.operation == "check_vault"
            else ""
        )
        self.vault_error.setVisible(bool(self.vault_error.text()))
        severity = "info"
        if self.snapshot.active_request_id:
            self.findings.setPlainText(
                (
                    "Checking vault"
                    if self.snapshot.busy_operation == "check_vault"
                    else "Loading accessible Brains"
                    if self.snapshot.busy_operation == "list_brains"
                    else "Converting source"
                    if self.snapshot.busy_operation == "convert_reviewed"
                    and self.snapshot.source_kind == "local-api"
                    else "Inspecting Brain"
                    if self.snapshot.busy_operation == "inspect"
                    and self.snapshot.source_kind == "local-api"
                    else "Converting archive"
                    if self.snapshot.busy_operation == "convert_reviewed"
                    else "Inspecting archive"
                )
                + "\nPlease wait..."
            )
        elif self.snapshot.feedback:
            self.findings.setPlainText(self.snapshot.feedback)
            severity = "error"
        elif result is not None:
            self.findings.setPlainText(
                TITLES.get(result.status, result.status)
                + (
                    "\nThis read-only check covers current vault structure and conventions. It does not repair files or prove preservation of source content."
                    if result.operation == "check_vault"
                    else ""
                )
                + (
                    "\n"
                    + "\n".join(
                        f.message
                        + (
                            "\n"
                            + (
                                "Affected file: "
                                if result.operation == "check_vault"
                                else "Reported leftover: "
                            )
                            + f.path
                            if f.path
                            and not (mode == 0 and f in self.snapshot.recovery_findings)
                            else ""
                        )
                        for f in result.findings[:100]
                    )
                    if result.findings
                    else ""
                    if result.operation == "check_vault"
                    else "\nVerified publication. The generated vault has not been checked."
                    if result.operation == "convert_reviewed"
                    and result.publication.receipt_verified
                    else "\nThe cause could not be identified. Open Diagnostic details and report the problem before another attempt."
                    if result.operation == "convert_reviewed"
                    else "\nThe cause could not be identified. Open Diagnostic details and report the problem before another attempt."
                    if result.outcome in ("failed", "refused")
                    else "\nReview the planned contents and pending checks below."
                )
                + (
                    f"\n{len(result.findings) - 100} further findings are available in Diagnostic details."
                    if len(result.findings) > 100
                    else ""
                )
                + (
                    "\nDiagnostic findings were omitted because the response limit was reached."
                    if result.diagnostic_omission
                    else ""
                )
            )
            severity = (
                "warning"
                if result.outcome in ("warnings", "issues")
                else "error"
                if result.outcome in ("refused", "failed")
                else "info"
            )
        else:
            self.findings.setPlainText(
                "Choose an existing vault folder to check its current structure and conventions. This read-only check does not repair files."
                if mode == 2
                else "Inspect the archive to see its planned contents. Nothing is written during inspection."
            )
        self.findings.setProperty("severity", severity)
        self.findings.style().unpolish(self.findings)
        self.findings.style().polish(self.findings)
        self.counts.setText(
            "    ".join(
                f"{title}: {getattr(result.counts, name) if getattr(result.counts, name) is not None else 'unavailable'}"
                for name, title in (
                    ("inventory_files", "Inventory files"),
                    ("markdown_files", "Markdown files"),
                    ("base_files", "Base files"),
                    ("read_markdown_files", "Markdown files read"),
                    ("read_base_files", "Base files read"),
                    ("category_notes", "Category notes"),
                    ("imported_notes", "Imported notes"),
                )
            )
            if result and result.operation == "check_vault"
            else "\n".join(
                (
                    f"Planned notes: {result.counts.planned_notes if result.counts.planned_notes is not None else 'unavailable'}    Planned resources: {result.counts.planned_assets if result.counts.planned_assets is not None else 'unavailable'}",
                    f"Planned categories: {result.counts.planned_category_notes if result.counts.planned_category_notes is not None else 'unavailable'}    Actual notes: {result.counts.actual_notes if result.counts.actual_notes is not None else 'unavailable'}",
                )
            )
            if result
            else ""
        )
        self.pending.setText(
            "Pending: "
            + "; ".join(
                CHECK_LABELS.get(check, "additional backend check")
                for check in result.pending
            )
            if result and result.pending
            else ""
        )

    def _render(self, *_):
        reviewing = self.tabs.currentIndex() == 3
        self.operation_pages.setCurrentIndex(1 if reviewing else 0)
        for button in (self.primary, self.recovery, self.close_button):
            button.setVisible(not reviewing)
        if reviewing:
            self._render_review_tab()
            return
        self.activity.setAccessibleName("Operation in progress")
        self.activity.setRange(0, 0)
        self.diagnostic_path.setVisible(bool(self.diagnostic_path.toPlainText()))
        mode = self.tabs.currentIndex()
        self.findings.setAccessibleName(
            "Check findings" if mode == 2 else "Inspection findings"
        )
        self.heading.setText(self.tabs.tabText(mode))
        self.explanation.setText(EXPLANATIONS[mode])
        self.source_heading.setText("Vault to check" if mode == 2 else "Source archive")
        selected = self.snapshot.vault if mode == 2 else self.snapshot.source
        self.source_name.setText(
            Path(selected).name
            if selected
            else "Choose a vault folder"
            if mode == 2
            else "Choose a BRZ archive"
        )
        self.source_path.setPlainText(
            selected or ("No vault selected" if mode == 2 else "No archive selected")
        )
        self.source_path.setAccessibleName(
            "Selected vault path" if mode == 2 else "Selected archive path"
        )
        self.choose.setText("Change…" if selected else "Choose…")
        self.choose.setAccessibleName(
            "Choose vault folder" if mode == 2 else "Choose source archive"
        )
        self.choose.setEnabled(
            not self.snapshot.active_request_id and not self.snapshot.close_pending
        )
        self.tabs.setEnabled(not self.snapshot.active_request_id)
        self.activity.setVisible(
            bool(self.snapshot.active_request_id or self.snapshot.validation_request_id)
        )
        primary_action = (
            "check_vault"
            if mode == 2
            else "convert_this_archive"
            if mode == 1 and "convert_this_archive" in self.snapshot.allowed_actions
            else self.snapshot.conversion_primary_action
            if mode == 0 and self.snapshot.conversion_primary_action
            else "inspect"
        )
        self.copy.setEnabled(
            "copy_details" in self.snapshot.allowed_actions
            and not self._diagnostic_busy
        )
        self.save.setEnabled(
            "save_diagnostic_report" in self.snapshot.allowed_actions
            and not self._diagnostic_busy
        )
        self.primary.setEnabled(
            self.snapshot.can_check_selected_vault
            if mode == 2
            else primary_action in self.snapshot.allowed_actions
            and not (mode == 0 and self._pending_form is not None)
        )
        self.primary.setText(
            {
                "check_vault": "Check vault",
                "convert_this_archive": "Convert this archive",
                "convert_with_warnings": "Convert with warnings",
                "convert": "Convert",
                "inspect": "Inspect archive",
            }[primary_action]
        )
        self.primary.setAccessibleName(self.primary.text())
        publication = self.snapshot.publication
        published = publication is not None and publication.receipt_verified
        for action, button in self.open_buttons.items():
            button.setEnabled(
                action in self.snapshot.allowed_actions and not self._completion_busy
            )
        self.published_check.setEnabled("check_vault" in self.snapshot.allowed_actions)
        self.completion_feedback.setVisible(bool(self.completion_feedback.text()))
        self.completion_path.setVisible(bool(self.completion_path.toPlainText()))
        locked = publication is not None and (
            publication.receipt_verified
            or publication.state == "unknown"
            and not self.snapshot.destination_review_acknowledged
        )
        retry = "retry" in self.snapshot.allowed_actions and (
            self.snapshot.retry_operation == "check_vault"
            and mode == 2
            or self.snapshot.retry_operation == "inspect"
            and mode != 2
            or self.snapshot.retry_operation == "convert_reviewed"
            and mode == 0
        )
        self.primary.setVisible(not (mode == 0 and published) and not retry)
        self.recovery.setVisible(
            retry
            or mode == 0
            and any(
                action in self.snapshot.allowed_actions
                for action in ("start_another_conversion", "review_destination")
            )
        )
        self.recovery.setText(
            "I reviewed the destination"
            if mode == 0 and "review_destination" in self.snapshot.allowed_actions
            else {
                "inspect": "Inspect again",
                "convert_reviewed": "Retry conversion",
                "check_vault": "Retry check",
            }.get(self.snapshot.retry_operation, "Retry")
            if retry
            else "Start another conversion"
        )
        self.recovery.setAccessibleName(self.recovery.text())
        recovery = []
        if publication is not None and publication.state == "unknown":
            recovery.append(
                "Publication status unknown. Previous destination: "
                + (publication.destination or "unavailable")
                + "\nReview that destination before acknowledging. Acknowledgment does not establish publication. Inspect the current source and validate a usable destination before another attempt."
            )
        recovery.extend(
            finding.message
            + ("\nReported leftover: " + finding.path if finding.path else "")
            for finding in self.snapshot.recovery_findings
        )
        self.recovery_status.setPlainText("\n".join(recovery))
        self.recovery_status.setVisible(mode == 0 and bool(recovery))
        if mode != 2 and locked:
            self.choose.setEnabled(False)
        if mode == 0 and self.snapshot.conversion_primary_action:
            self.primary.setToolTip(
                "Choose a valid destination before converting."
                if primary_action not in self.snapshot.allowed_actions
                else "Convert the current reviewed source with the warnings shown above."
                if primary_action == "convert_with_warnings"
                else "Convert the reviewed source into the displayed fresh vault."
            )
        self.destination_form.setVisible(mode == 0 and not published)
        self.published_panel.setVisible(mode == 0 and published)
        self.published_path.setPlainText(publication.destination if published else "")
        self.choose_parent_button.setEnabled(
            not self.snapshot.active_request_id
            and not self.snapshot.close_pending
            and not locked
        )
        self.vault_name.setEnabled(
            not self.snapshot.active_request_id
            and not self.snapshot.close_pending
            and not locked
        )
        if self._pending_form is None:
            self.vault_name.setText(self.snapshot.vault_name)
            self.parent_path.setText(self.snapshot.parent or "")
        errors = () if self._pending_form else self.snapshot.field_errors
        for widget, field in (
            (self.parent_error, "parent"),
            (self.name_error, "vault_name"),
            (self.destination_error, "destination"),
        ):
            name_error = (
                validate_vault_name(self.vault_name.text())
                if field == "vault_name"
                and (self._name_edited or self.snapshot.parent is not None)
                else None
            )
            widget.setText(
                (name_error.message if name_error else "")
                if field == "vault_name"
                else "\n".join(
                    error.message for error in errors if error.field == field
                )
            )
            widget.setVisible(bool(widget.text()))
        validating = self._pending_form is not None or self.snapshot.validation_pending
        self.destination_path.setPlainText(
            self.snapshot.destination
            if self.snapshot.destination and not validating
            else "Complete path unavailable"
            if not validating
            else "Waiting for destination validation…"
        )
        validation = self.snapshot.destination_validation
        self.validation_status.setText(
            "Checking destination…"
            if validating
            else "Destination looks valid. Final checks run during conversion."
            if validation and validation.outcome == "valid"
            else ""
            if validation and validation.outcome == "failed"
            else ""
            if validation
            else "Review the destination and validate a corrected choice before another conversion."
            if publication is not None
            else ""
            if errors
            else "Choose an output parent folder."
        )
        self.validation_status.setVisible(bool(self.validation_status.text()))
        self._render_operation_results(mode)
        self._render_api(mode, locked)
        self._elapsed()

    def _present_review(self, state):
        self.workbench.present(state)
        if (
            self._update_background_requested
            and state.close_disposition == "background"
        ):
            self._update_background_requested = False
            self.showMinimized()
        if (
            self._update_close_requested is not None
            and not state.active_request_id
            and state.reply is not None
            and state.reply.code == "context_closed"
        ):
            self._update_close_requested = None
            self.workbench.discard_local()
            if self.snapshot.active_request_id or self.snapshot.validation_request_id:
                self.submit(SimpleCommand(command="request_close"))
            else:
                self._may_close = True
                self.close()
            return
        if self.tabs.currentIndex() == 3:
            self._render()

    def _elapsed(self):
        if self.tabs.currentIndex() == 3:
            self.guidance.setText(self.workbench.status_text)
            return
        if self.snapshot.active_request_id or self.snapshot.validation_request_id:
            seconds = (
                int(monotonic() - self._started) if self._started is not None else 0
            )
            noun = "Brain" if self.snapshot.source_kind == "local-api" else "archive"
            operation = {
                "check_vault": "Checking vault",
                "convert_reviewed": "Converting " + noun,
                "inspect": "Inspecting " + noun,
                "list_brains": "Loading accessible Brains",
            }.get(self.snapshot.busy_operation, "Validating destination")
            self.guidance.setText(
                ("Close requested. " if self.snapshot.close_pending else "")
                + f"{operation} · {seconds // 60}:{seconds % 60:02d} elapsed"
            )
        else:
            self.guidance.setText(
                "Checking does not change the selected vault."
                if self.tabs.currentIndex() == 2
                else "Verified vault created. Review the published path and any reported follow-up error."
                if self.snapshot.publication is not None
                and self.snapshot.publication.receipt_verified
                else "Review the destination before another attempt. Publication could not be established."
                if self.snapshot.publication is not None
                and self.snapshot.publication.state == "unknown"
                else "Inspection and preliminary validation are read-only."
            )

    def closeEvent(self, event):
        if self._may_close:
            self.close_accepted.emit()
            event.accept()
        else:
            event.ignore()
            if self.workbench.has_review:
                self.tabs.setCurrentIndex(3)
                self.workbench.open_close_choices()
            else:
                self.submit(SimpleCommand(command="request_close"))

    def _review_close_choice(self, choice, revision):
        state = self.workbench.snapshot
        if state is None or state.revision != revision:
            self.workbench.open_close_choices()
            return
        if choice == "save" and self.workbench.local_draft:
            return
        self.workbench.finish_close_choice()
        if choice == "continue" and not state.active_request_id:
            return
        if choice in ("save", "discard", "close"):
            self._update_close_requested = choice
            if (
                choice not in state.close_options
                and choice == "discard"
                and state.close_options == ("close",)
            ):
                choice = "close"
        if choice in state.close_options:
            if choice == "background":
                self._update_background_requested = True
            self.runner.request_update_close(choice, expected_revision=revision)

    def shutdown(self):
        self._timer.stop()
        if self._focus_tracking:
            QApplication.instance().focusChanged.disconnect(self._focus_changed)
            self._focus_tracking = False
        self.runner.shutdown()
