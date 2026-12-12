"""The Iris task sheet and controls for backend-owned operations."""

import os
import sys
from collections import Counter
from functools import partial
from math import ceil
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QDir, QEvent, QMimeData, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QTextOption
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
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
from brz2obsidian_ui.appearance import appearance_stylesheet, icon, pixmap
from brz2obsidian_ui.platform_actions import CompletionActions, DiagnosticActions
from brz2obsidian_ui.validation import api_configuration
from brz2obsidian_ui.workbench import UpdateWorkbench

EXPLANATIONS = (
    "Convert a TheBrain archive into a new Obsidian vault.",
    "Preview the contents without creating a vault.",
    "Check an existing vault without changing it.",
)
OPERATIONS = (
    ("Convert", "convert", "Create a vault"),
    ("Inspect", "inspect", "Inspect an archive"),
    ("Check vault", "check", "Check a vault"),
    ("Update vault", "update", "Review an update"),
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
CONTENT_COUNTS = (
    ("notes", "notes", "file"),
    ("assets", "resources", "clip"),
    ("category_notes", "categories", "grid"),
)
VAULT_COUNTS = (
    ("inventory_files", "Inventory files"),
    ("markdown_files", "Markdown files"),
    ("base_files", "Base files"),
    ("read_markdown_files", "Markdown files read"),
    ("read_base_files", "Base files read"),
    ("category_notes", "Category notes"),
    ("imported_notes", "Imported notes"),
)
ASSETS = Path(__file__).with_name("assets")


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


def result_count(value):
    return "unavailable" if value is None else f"{value:,}"


def result_severity(result):
    if result.outcome in ("refused", "failed") or any(
        finding.severity == "error" for finding in result.findings
    ):
        return "error"
    if (
        result.outcome in ("warnings", "issues")
        or result.diagnostic_omission
        or any(finding.severity == "warning" for finding in result.findings)
    ):
        return "warning"
    return "success" if result.outcome == "clean" else "info"


def result_badge(result, severity):
    if severity == "warning":
        if result.diagnostic_omission:
            return "Details incomplete"
        if result.operation == "check_vault":
            return "Issues found"
        if (
            result.operation == "convert_reviewed"
            and result.publication.receipt_verified
        ):
            return "Vault created with warnings"
        warnings = sum(finding.severity == "warning" for finding in result.findings)
        return {0: "Source warnings", 1: "1 warning"}.get(
            warnings, f"{warnings:,} warnings"
        )
    if severity == "success":
        return {
            "check_clean": "No issues found",
            "inspection_clean": "No warnings",
            "conversion_created": "Vault created",
        }.get(result.status, "")
    return ""


def result_findings(result, recovery_findings):
    grouped = Counter()
    findings = result.findings[:100]
    mixed = len({finding.severity for finding in findings}) > 1
    for finding in findings:
        text = finding.message
        if finding.path and finding not in recovery_findings:
            title = (
                "Reported leftover"
                if finding.code == "cleanup_failure"
                else "Affected file"
            )
            text += f"\n{title}: {finding.path}"
        if mixed:
            text = f"{finding.severity.capitalize()}: {text}"
        grouped[text] += 1
    details = [
        f"{text}\n{count:,} occurrences" if count > 1 else text
        for text, count in grouped.items()
    ]
    further = len(result.findings) - len(findings)
    if further:
        details.append(
            f"{further:,} further findings are available in Diagnostic details."
            if result.diagnostic_text
            else f"The list shows the first 100 findings ({further:,} more)."
        )
    return details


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


class TaskHero(QFrame):
    def __init__(self, heading="", explanation=""):
        super().__init__(objectName="taskHero")
        self._art = QLabel(self)
        self._art.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._art.setFixedSize(268, 110)
        self._art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.heading = label(heading, "heading")
        self.explanation = label(explanation, "heroExplanation")
        layout = QVBoxLayout(self)
        layout.setSpacing(3)
        layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.heading)
        layout.addWidget(self.explanation)

    def set_appearance(self, dark_mode):
        theme = "dark" if dark_mode else "light"
        art = QIcon(str(ASSETS / f"hero-{theme}.svg"))
        self._art.setPixmap(art.pixmap(self._art.size(), self.devicePixelRatioF()))

    def resizeEvent(self, event):
        width = event.size().width()
        compact = width < 646
        self._art.setVisible(not compact)
        self._art.move(width - self._art.width() - 13, 0)
        self.layout().setContentsMargins(
            19 if compact else 34, 16, 19 if compact else 283, 16
        )
        self.setMinimumHeight(92 if compact else 110)
        super().resizeEvent(event)


class MetricStrip(QWidget):
    def __init__(self):
        super().__init__(objectName="resultMetrics")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.metric_icons = []

    def resizeEvent(self, event):
        super().resizeEvent(event)
        for metric_icon in self.metric_icons:
            metric_icon.setVisible(event.size().width() >= 460)


class MetricValue(QLabel):
    def __init__(self):
        super().__init__(objectName="resultMetricValue")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self._value = ""

    def set_value(self, text):
        self._value = text
        self.setToolTip(text)
        self._elide()

    def _elide(self):
        self.setText(
            self.fontMetrics().elidedText(
                self._value, Qt.TextElideMode.ElideRight, self.contentsRect().width()
            )
        )

    def minimumSizeHint(self):
        return QSize(28, super().minimumSizeHint().height())

    def sizeHint(self):
        return QSize(
            self.fontMetrics().horizontalAdvance(self._value) + 2,
            super().sizeHint().height(),
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()


class Footer(QWidget):
    """Keep guidance and current actions readable when horizontal space runs out."""

    def resizeEvent(self, event):
        compact = event.size().width() < 650
        direction = (
            QBoxLayout.Direction.TopToBottom
            if compact
            else QBoxLayout.Direction.LeftToRight
        )
        self.layout().setDirection(direction)
        margins = (17, 10, 17, 11) if compact else (30, 15, 30, 15)
        self.layout().setContentsMargins(*margins)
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
        self.hero.set_appearance(dark_mode)
        self.update_hero.set_appearance(dark_mode)
        self.workbench.set_appearance(dark_mode)
        action = "Switch to Light mode" if dark_mode else "Switch to Dark mode"
        self.appearance_switch.setIcon(
            icon("sun" if dark_mode else "moon", dark_mode=dark_mode, accent=True)
        )
        self.appearance_switch.setAccessibleName(action)
        self.appearance_switch.setToolTip(action)
        self._refresh_tab_icons()
        self._refresh_source_icons()
        folder_icon = icon("folder", dark_mode=dark_mode, accent=True)
        folder_icon.addPixmap(
            pixmap("folder", 24, dark_mode=dark_mode, color_role="disabled_text"),
            QIcon.Mode.Disabled,
        )
        self.choose_parent_button.setIcon(folder_icon)
        self.destination_icon.setPixmap(
            pixmap("folder", 16, dark_mode=dark_mode, accent=False)
        )
        primary_icon = icon("go", dark_mode=dark_mode, on_accent=True)
        primary_icon.addPixmap(
            pixmap("go", 24, dark_mode=dark_mode), QIcon.Mode.Disabled
        )
        self.primary.setIcon(primary_icon)
        self._refresh_footer_icon()
        self._apply_result_icons(dark_mode)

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
        outer.setContentsMargins(0, 0, 0, 0)
        sheet = QFrame(objectName="sheet")
        layout = QVBoxLayout(sheet)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        self.header = QWidget(objectName="header")
        self.header.setFixedHeight(66)
        self._header_layout = QGridLayout(self.header)
        self._header_layout.setHorizontalSpacing(18)
        self._header_layout.setVerticalSpacing(0)
        self._header_layout.setColumnStretch(1, 1)
        self._header_layout.setRowMinimumHeight(0, 40)
        self._brand = QWidget(objectName="brandGroup")
        brand_row = QHBoxLayout(self._brand)
        brand_row.setContentsMargins(0, 0, 0, 0)
        brand_row.setSpacing(9)
        self._logo = QLabel(objectName="brandLogo")
        self._logo.setFixedSize(31, 31)
        self._logo.setPixmap(QIcon(str(ASSETS / "logo.svg")).pixmap(31, 31))
        brand_row.addWidget(self._logo)
        brand_row.addWidget(QLabel("brz2obsidian", objectName="brand"))
        self.appearance_switch = QToolButton(objectName="appearanceSwitch")
        self.appearance_switch.setCheckable(True)
        self.appearance_switch.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.appearance_switch.setFixedSize(35, 35)
        self.appearance_switch.setIconSize(QSize(18, 18))
        self.appearance_switch.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.tabs = QTabBar(objectName="operationTabs")
        self.tabs.setAccessibleName("Operation")
        self.tabs.setDrawBase(False)
        self.tabs.setUsesScrollButtons(False)
        self.tabs.setElideMode(Qt.TextElideMode.ElideNone)
        self.tabs.setIconSize(QSize(17, 17))
        for title, _, _ in OPERATIONS:
            self.tabs.addTab(title)
        self.tabs.currentChanged.connect(self._refresh_tab_icons)
        self.tabs.currentChanged.connect(self._render)
        layout.addWidget(self.header)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll_layout = QVBoxLayout(content)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(0)
        self.hero = TaskHero(OPERATIONS[0][2], EXPLANATIONS[0])
        self.heading = self.hero.heading
        self.explanation = self.hero.explanation
        scroll_layout.addWidget(self.hero)
        sections = QWidget()
        scroll_layout.addWidget(sections, 1)
        self._body = body = QVBoxLayout(sections)
        body.setContentsMargins(34, 20, 34, 20)
        body.setSpacing(14)
        self.source_heading = label("Source", "sectionTitle")
        source_header = QHBoxLayout()
        source_header.addWidget(self.source_heading, 1)
        self.source_segments = QWidget(objectName="sourceSegments")
        self.source_segments.setAccessibleName("Source kind")
        source_segments = QHBoxLayout(self.source_segments)
        source_segments.setContentsMargins(3, 3, 3, 3)
        source_segments.setSpacing(2)
        self.source_group = QButtonGroup(self.source_segments)
        for index, name in enumerate(("BRZ archive", "Local API")):
            button = QToolButton(objectName="sourceSegment")
            button.setText(name)
            button.setAccessibleName(name)
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.source_group.addButton(button, index)
            source_segments.addWidget(button)
        self.source_group.button(0).setChecked(True)
        self.source_group.idClicked.connect(self._source_kind_changed)
        source_header.addWidget(self.source_segments)
        body.addLayout(source_header)
        self.source_card = QFrame(objectName="sourceCard")
        self.source_card.setProperty("empty", True)
        source_row = QHBoxLayout(self.source_card)
        source_row.setContentsMargins(15, 13, 15, 13)
        source_row.setSpacing(14)
        self.source_icon = QLabel(objectName="sourceIcon")
        self.source_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.source_icon.setFixedSize(42, 44)
        source_row.addWidget(self.source_icon)
        source_text = QVBoxLayout()
        source_text.setSpacing(3)
        self.source_name = label("Choose a BRZ archive", "sourceName")
        self.source_hint = label("Select a .brz export from TheBrain.", "sourceHint")
        self.source_path = PathText()
        self.source_path.setAccessibleName("Selected archive path")
        source_text.addWidget(self.source_name)
        source_text.addWidget(self.source_hint)
        source_text.addWidget(self.source_path)
        source_row.addLayout(source_text, 1)
        self.choose = QPushButton("Browse…", objectName="sourceChoose")
        self.choose.setAccessibleName("Choose source archive")
        self.choose.clicked.connect(self.choose_source)
        source_row.addWidget(self.choose)
        body.addWidget(self.source_card)
        self.api_panel = QWidget(objectName="apiPanel")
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
        self.api_brains = QComboBox()
        self.api_brains.setAccessibleName("Accessible Brains")
        self.api_brains.view().setTextElideMode(Qt.TextElideMode.ElideRight)
        self.api_brains.setMinimumContentsLength(12)
        self.api_brains.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.api_brains.currentIndexChanged.connect(self._api_brain_chosen)
        brains_row = QHBoxLayout()
        brains_row.setSpacing(11)
        brains_row.addWidget(self.api_brains, 1)
        brains_row.addWidget(self.api_refresh)
        api_layout.addLayout(brains_row)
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
        result_panel = QWidget()
        body.addWidget(result_panel)
        self._build_results_panel(QVBoxLayout(result_panel))
        self.destination_form = QWidget()
        destination = QVBoxLayout(self.destination_form)
        destination.setContentsMargins(0, 0, 0, 0)
        destination.setSpacing(11)
        divider = QFrame(objectName="divider")
        divider.setFrameShape(QFrame.Shape.HLine)
        destination.addWidget(divider)
        destination.addSpacing(8)
        destination_header = QHBoxLayout()
        destination_header.addWidget(label("Destination", "sectionTitle"), 1)
        destination.addLayout(destination_header)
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
        self.parent_path = QLineEdit(objectName="parentInput")
        self.parent_path.setReadOnly(True)
        self.parent_path.setAccessibleName("Output parent folder")
        self.parent_path.setPlaceholderText("Choose a folder")
        parent_title.setBuddy(self.parent_path)
        parent.addWidget(parent_title)
        parent_field = QFrame(objectName="parentField")
        parent_row = QHBoxLayout(parent_field)
        parent_row.setContentsMargins(0, 1, 4, 1)
        parent_row.setSpacing(0)
        parent_row.addWidget(self.parent_path, 1)
        self.choose_parent_button = QPushButton(objectName="parentBrowse")
        self.choose_parent_button.setAccessibleName("Choose output parent folder")
        self.choose_parent_button.setToolTip("Choose output parent folder")
        self.choose_parent_button.setFixedSize(33, 32)
        self.choose_parent_button.setIconSize(QSize(18, 18))
        self.choose_parent_button.clicked.connect(self.choose_parent)
        parent_row.addWidget(self.choose_parent_button)
        parent.addWidget(parent_field)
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
        self.vault_name.setPlaceholderText("Name of new vault")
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
        self.destination_path_line = QWidget()
        path_row = QHBoxLayout(self.destination_path_line)
        path_row.setContentsMargins(0, 0, 0, 0)
        path_row.setSpacing(7)
        self.destination_icon = QLabel()
        self.destination_icon.setFixedSize(16, 16)
        path_row.addWidget(self.destination_icon, 0, Qt.AlignmentFlag.AlignTop)
        self.destination_path = PathText(name="destinationPath")
        self.destination_path.setAccessibleName("Complete destination path")
        path_row.addWidget(self.destination_path, 1)
        destination.addWidget(self.destination_path_line)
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
        destination_header.addWidget(self.destination_details_toggle)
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
        update_page = QWidget()
        update_layout = QVBoxLayout(update_page)
        update_layout.setContentsMargins(0, 0, 0, 0)
        update_layout.setSpacing(0)
        self.update_hero = TaskHero(
            OPERATIONS[3][2], "Review incoming changes before applying them."
        )
        update_layout.addWidget(self.update_hero)
        update_layout.addWidget(self.workbench, 1)
        self.operation_pages.addWidget(update_page)
        self.workbench.availability_changed.connect(self._render)
        self.workbench.close_choice.connect(self._review_close_choice)
        layout.addWidget(self.operation_pages, 1)
        footer = Footer(objectName="footer")
        footer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        footer.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        foot = QHBoxLayout(footer)
        foot.setContentsMargins(30, 15, 30, 15)
        foot.setSpacing(9)
        footer_status = QHBoxLayout()
        footer_status.setSpacing(8)
        self.footer_icon = QLabel(objectName="footerIcon")
        self.footer_icon.setFixedSize(16, 16)
        footer_status.addWidget(self.footer_icon, 0, Qt.AlignmentFlag.AlignVCenter)
        self.guidance = label("Nothing is written during inspection.", "footerStatus")
        footer_status.addWidget(self.guidance, 1)
        foot.addLayout(footer_status, 1)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        foot.addLayout(actions)
        self.activity = QProgressBar()
        self.activity.setRange(0, 0)
        self.activity.setFixedWidth(60)
        self.activity.setAccessibleName("Operation in progress")
        actions.addWidget(self.activity)
        self.close_button = QPushButton("Close")
        self.close_button.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        self.close_button.setMinimumWidth(70)
        self.close_button.clicked.connect(self.close)
        actions.addWidget(self.close_button)
        self.recovery = QPushButton("Start another conversion")
        self.recovery.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.recovery.setAccessibleName("Start another conversion")
        self.recovery.clicked.connect(self._recovery_action)
        actions.addWidget(self.recovery)
        self.primary = QPushButton("Inspect archive", objectName="primary")
        self.primary.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.primary.setAccessibleName("Inspect archive")
        self.primary.setMinimumWidth(120)
        self.primary.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.primary.setIconSize(QSize(16, 16))
        self.primary.clicked.connect(self._primary_action)
        actions.addWidget(self.primary)
        layout.addWidget(footer)
        outer.addWidget(sheet)
        self._compact_header = None
        self._tab_glyphs = None
        self.setCentralWidget(surround)
        self._resize_iris()
        QWidget.setTabOrder(self.tabs, self.appearance_switch)
        QWidget.setTabOrder(self.warning_disclosure, self.findings)
        QWidget.setTabOrder(self.findings, self.pending_disclosure)
        QWidget.setTabOrder(self.pending_disclosure, self.pending)
        QWidget.setTabOrder(self.pending, self.disclosure)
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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.centralWidget() is not None:
            self._resize_iris()

    def _resize_iris(self):
        width = self.width()
        compact = width < 646
        glyphs = width >= 735
        if compact == self._compact_header and glyphs == self._tab_glyphs:
            return
        self._compact_header = compact
        self._tab_glyphs = glyphs
        top = self._header_layout
        for widget in (self._brand, self.tabs, self.appearance_switch):
            top.removeWidget(widget)
        if compact:
            top.setContentsMargins(16, 10, 16, 0)
            top.addWidget(self._brand, 0, 0)
            top.addWidget(self.appearance_switch, 0, 2)
            top.addWidget(self.tabs, 1, 0, 1, 3)
            self.header.setFixedHeight(92)
            self.tabs.setFixedHeight(42)
            self._body.setContentsMargins(19, 16, 19, 20)
            self.source_icon.setFixedSize(34, 36)
            self.source_card.layout().setContentsMargins(10, 10, 10, 10)
        else:
            inset = 27 if glyphs else 19
            top.setContentsMargins(inset, 0, inset, 0)
            top.addWidget(self._brand, 0, 0)
            top.addWidget(self.tabs, 0, 1, Qt.AlignmentFlag.AlignHCenter)
            top.addWidget(self.appearance_switch, 0, 2)
            self.header.setFixedHeight(66)
            self.tabs.setFixedHeight(66)
            self._body.setContentsMargins(34, 20, 34, 20)
            self.source_icon.setFixedSize(42, 44)
            self.source_card.layout().setContentsMargins(15, 13, 15, 13)
        self.tabs.setExpanding(compact)
        self.tabs.setProperty("compact", not glyphs)
        self.tabs.setProperty("stacked", compact)
        self.tabs.style().unpolish(self.tabs)
        self.tabs.style().polish(self.tabs)
        self._refresh_tab_icons()
        self._size_source_card()

    def _refresh_tab_icons(self, *_):
        for index, (_, name, _) in enumerate(OPERATIONS):
            self.tabs.setTabIcon(
                index,
                QIcon()
                if not self._tab_glyphs
                else icon(
                    name,
                    dark_mode=self.appearance_switch.isChecked(),
                    accent=index == self.tabs.currentIndex(),
                ),
            )

    def _refresh_source_icons(self):
        dark = self.appearance_switch.isChecked()
        name = "folder" if self.tabs.currentIndex() == 2 else "archive"
        self.source_icon.setPixmap(pixmap(name, 22, dark_mode=dark, accent=True))
        empty = self.source_card.property("empty")
        self.choose.setIcon(
            icon("folder", dark_mode=dark, on_accent=True) if empty else QIcon()
        )

    def _size_source_card(self):
        empty = self.source_card.property("empty")
        self.source_card.setMinimumHeight(
            78 if empty and not self._compact_header else 0
        )

    def _refresh_footer_icon(self):
        name = "lock"
        if (
            self.tabs.currentIndex() == 3
            or self.snapshot.active_request_id
            or self._validating_destination()
        ):
            name = "info"
        elif self._conversion_warnings():
            name = "warning"
        elif self._destination_ready():
            name = "ok"
        self.footer_icon.setPixmap(
            pixmap(name, 14, dark_mode=self.appearance_switch.isChecked())
        )

    def _validating_destination(self):
        return self._pending_form is not None or self.snapshot.validation_pending

    def _destination_ready(self):
        return (
            self.tabs.currentIndex() == 0
            and not self._validating_destination()
            and self.snapshot.reviewed is not None
            and self.snapshot.destination_validation is not None
            and self.snapshot.destination_validation.outcome == "valid"
        )

    def _conversion_warnings(self):
        return (
            self.tabs.currentIndex() == 0
            and self.snapshot.conversion_primary_action == "convert_with_warnings"
        )

    def submit(self, command):
        self.runner.submit(command)

    def _source_kind_changed(self, index):
        if not self._updating_api:
            self.submit(SetSourceKind(kind="local-api" if index == 1 else "brz"))

    def _render_source(self, mode):
        self.source_heading.setText("Vault to check" if mode == 2 else "Source")
        selected = self.snapshot.vault if mode == 2 else self.snapshot.source
        self.source_name.setText(
            Path(selected).name
            if selected
            else "Choose a vault folder"
            if mode == 2
            else "Choose a BRZ archive"
        )
        self.source_hint.setVisible(not selected and mode != 2)
        path_text = selected or ("No vault selected" if mode == 2 else "")
        self.source_path.setPlainText(path_text)
        self.source_path.setAccessibleName(
            "Selected vault path" if mode == 2 else "Selected archive path"
        )
        self.source_path.setVisible(bool(path_text))
        empty = not selected
        if self.source_card.property("empty") != empty:
            self.source_card.setProperty("empty", empty)
            for widget in (self.source_card, self.choose, self.source_path):
                widget.style().unpolish(widget)
                widget.style().polish(widget)
        self._size_source_card()
        self.choose.setText("Change…" if selected else "Browse…")
        self.choose.setAccessibleName(
            "Choose vault folder" if mode == 2 else "Choose source archive"
        )
        self.choose.setEnabled(
            not self.snapshot.active_request_id and not self.snapshot.close_pending
        )
        self._refresh_source_icons()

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
        if self._updating_api or self.snapshot.source_kind != "local-api":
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
        kind_index = 1 if self.snapshot.source_kind == "local-api" else 0
        self.source_group.button(kind_index).setChecked(True)
        self.source_segments.setVisible(mode != 2)
        self.source_segments.setEnabled(not busy)
        self.api_panel.setVisible(api)
        self.api_panel.setEnabled(not busy)
        self.source_card.setVisible(
            not api
            or isinstance(self.snapshot.source_selection, LocalApiSourceSelection)
        )
        self.choose.setVisible(not api)
        if api:
            self.heading.setText(OPERATIONS[0][2] if mode == 0 else "Inspect a Brain")
            self.explanation.setText(
                "Convert a local Brain into a new Obsidian vault."
                if mode == 0
                else EXPLANATIONS[1]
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
            self.source_path.setVisible(bool(selected_id))
            self.source_hint.hide()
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

    def _disclose_warnings(self, expanded):
        self.warning_disclosure.setText(
            ("▾ " if expanded else "▸ ") + self.warning_disclosure.accessibleName()
        )
        self.findings.setVisible(expanded)

    def _disclose_pending(self, expanded):
        self.pending_disclosure.setText(
            ("▾ " if expanded else "▸ ") + self.pending_disclosure.accessibleName()
        )
        self.pending.setVisible(expanded and bool(self.pending.text()))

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
            self.warning_disclosure.setChecked(False)
            self.pending_disclosure.setChecked(False)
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
        self._refresh_footer_icon()

    def _build_results_panel(self, body):
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)
        heading = QHBoxLayout()
        self.result_heading = label("Inspection", "sectionTitle")
        heading.addWidget(self.result_heading, 1)
        self.result_status_pill = QWidget(objectName="resultStatusPill")
        self.result_status_pill.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        status_row = QHBoxLayout(self.result_status_pill)
        status_row.setContentsMargins(10, 4, 10, 4)
        status_row.setSpacing(6)
        self.result_status_icon = QLabel()
        self.result_status_icon.setFixedSize(13, 13)
        status_row.addWidget(self.result_status_icon)
        self.result_status = label("", "resultStatus")
        self.result_status.setWordWrap(False)
        self.result_status.setSizePolicy(
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Preferred
        )
        status_row.addWidget(self.result_status)
        heading.addWidget(self.result_status_pill)
        body.addLayout(heading)

        self.result_prompt = QWidget(objectName="resultPrompt")
        self.result_prompt.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        prompt = QHBoxLayout(self.result_prompt)
        prompt.setContentsMargins(14, 14, 14, 14)
        prompt.setSpacing(10)
        self.result_prompt_icon = QLabel()
        self.result_prompt_icon.setFixedSize(18, 18)
        prompt.addWidget(self.result_prompt_icon)
        self.result_prompt_text = label("", "resultPromptText")
        prompt.addWidget(self.result_prompt_text, 1)
        body.addWidget(self.result_prompt)

        self.warning_notice = QWidget(objectName="warningNotice")
        warning = QVBoxLayout(self.warning_notice)
        warning.setContentsMargins(14, 7, 14, 7)
        warning.setSpacing(2)
        self.warning_summary = label("", "warningSummary")
        warning.addWidget(self.warning_summary)
        self.warning_disclosure = QPushButton(
            "▸ Review affected files", objectName="warningDisclosure"
        )
        self.warning_disclosure.setAccessibleName("Review affected files")
        self.warning_disclosure.setCheckable(True)
        self.warning_disclosure.toggled.connect(self._disclose_warnings)
        warning.addWidget(self.warning_disclosure, 0, Qt.AlignmentFlag.AlignLeft)
        body.addWidget(self.warning_notice)

        self.findings = PathText(name="findings")
        self.findings.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.findings.setAccessibleName("Inspection findings")
        body.addWidget(self.findings)
        self.recovery_status = PathText(name="recoveryGuidance")
        self.recovery_status.setAccessibleName("Conversion recovery guidance")
        body.addWidget(self.recovery_status)
        self._build_result_metrics()
        body.addWidget(self.result_metrics)
        self.result_summary = label("", "resultSummary")
        body.addWidget(self.result_summary)
        self.counts = label("", "muted")
        body.addWidget(self.counts)

        disclosure_row = QHBoxLayout()
        self.pending = label("", "resultSummary")
        self.pending_disclosure = QPushButton(
            "▸ Pending checks", objectName="pendingDisclosure"
        )
        self.pending_disclosure.setAccessibleName("Pending checks")
        self.pending_disclosure.setCheckable(True)
        self.pending_disclosure.toggled.connect(self._disclose_pending)
        disclosure_row.addWidget(self.pending_disclosure)
        disclosure_row.addStretch()
        self.disclosure = QPushButton(
            "▸ Diagnostic details", objectName="diagnosticDisclosure"
        )
        self.disclosure.setCheckable(True)
        self.disclosure.setAccessibleName("Diagnostic details")
        self.disclosure.toggled.connect(self._disclose)
        disclosure_row.addWidget(self.disclosure)
        body.addLayout(disclosure_row)
        body.addWidget(self.pending)
        self._build_diagnostic_details(body)

    def _build_diagnostic_details(self, body):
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

    def _build_result_metrics(self):
        self.result_metrics = MetricStrip()
        row = QHBoxLayout(self.result_metrics)
        row.setContentsMargins(0, 10, 0, 10)
        row.setSpacing(0)
        self._metric_fields = []
        for field, name, glyph in CONTENT_COUNTS:
            if self._metric_fields:
                divider = QFrame(objectName="resultMetricDivider")
                divider.setFrameShape(QFrame.Shape.NoFrame)
                divider.setFixedWidth(1)
                row.addWidget(divider)
            metric = QHBoxLayout()
            metric.setContentsMargins(5, 0, 5, 0)
            metric.setSpacing(8)
            metric_icon = QLabel(objectName="resultMetricIcon")
            metric_icon.setFixedSize(21, 21)
            metric.addStretch()
            metric.addWidget(metric_icon)
            fields = QVBoxLayout()
            fields.setSpacing(1)
            value = MetricValue()
            caption = QLabel(objectName="resultMetricLabel")
            caption.setTextFormat(Qt.TextFormat.PlainText)
            caption.setWordWrap(True)
            fields.addWidget(value)
            fields.addWidget(caption)
            self._metric_fields.append(
                (field, name, glyph, metric_icon, value, caption)
            )
            self.result_metrics.metric_icons.append(metric_icon)
            metric.addLayout(fields)
            metric.addStretch()
            row.addLayout(metric, 1)

    def _apply_result_icons(self, dark_mode):
        for _, _, glyph, metric_icon, value, _ in self._metric_fields:
            metric_icon.setPixmap(pixmap(glyph, 21, dark_mode=dark_mode, accent=True))
            value._elide()
        self.result_prompt_icon.setPixmap(
            pixmap("inspect", 18, dark_mode=dark_mode, accent=True)
        )
        self._refresh_result_status_icon(dark_mode)

    def _refresh_result_status_icon(self, dark_mode):
        glyph, role = {
            "warning": ("warning", "warning_line"),
            "success": ("ok", "success_text"),
        }.get(self.result_status_pill.property("severity"), ("info", "muted"))
        self.result_status_icon.setPixmap(
            pixmap(glyph, 13, dark_mode=dark_mode, color_role=role)
        )

    def _empty_result_message(self, mode):
        is_api = self.snapshot.source_kind == "local-api"
        if self.snapshot.active_request_id:
            noun = "Brain" if is_api else "archive"
            heading = {
                "check_vault": "Checking vault",
                "list_brains": "Loading accessible Brains",
                "convert_reviewed": f"Converting {'source' if is_api else noun}",
            }.get(self.snapshot.busy_operation, f"Inspecting {noun}")
            return heading + "\nPlease wait..."
        if self.snapshot.feedback:
            return self.snapshot.feedback
        if mode == 2:
            return "Choose an existing vault folder to check its current structure and conventions."
        if is_api:
            return "Inspect the selected Brain to preview its contents. Inspection is read-only."
        return "Inspect the archive to preview notes, resources and categories before conversion."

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
        current = result is not None and not (
            self.snapshot.active_request_id or self.snapshot.feedback
        )
        self.disclosure.setVisible(
            bool(result or self.snapshot.active_request_id or self.snapshot.feedback)
        )
        if current:
            self._render_current_result(result, mode)
            return
        self.result_heading.setText("Vault check" if mode == 2 else "Inspection")
        for widget in (
            self.warning_notice,
            self.result_status_pill,
            self.result_metrics,
            self.result_summary,
            self.counts,
            self.pending_disclosure,
            self.pending,
        ):
            widget.hide()
        message = self._empty_result_message(mode)
        is_prompt = not (self.snapshot.active_request_id or self.snapshot.feedback)
        self.result_prompt_text.setText(message if is_prompt else "")
        self.result_prompt.setVisible(is_prompt)
        self.findings.setPlainText(message)
        self.findings.setVisible(not is_prompt)
        self._set_result_severity("error" if self.snapshot.feedback else "info")

    def _render_current_result(self, result, mode):
        self.result_prompt.hide()
        self.result_heading.setText(
            {
                "inspect": "Inspection results",
                "convert_reviewed": "Conversion result",
                "check_vault": "Vault check",
            }.get(result.operation, "Inspection")
        )
        severity = result_severity(result)
        title = TITLES.get(result.status, result.status)
        badge = result_badge(result, severity)
        self.result_status.setText(badge)
        self.result_status.setAccessibleName(
            badge if result.diagnostic_omission else title
        )
        self.result_status_pill.setVisible(bool(badge))
        self._set_result_severity(severity)
        self._render_result_messages(result, mode, severity, title, badge)
        self._render_result_counts(result, severity)

    def _render_result_messages(self, result, mode, severity, title, badge):
        recovery = self.snapshot.recovery_findings if mode == 0 else ()
        details = result_findings(result, recovery)
        show_warning = severity == "warning"
        self.warning_notice.setVisible(show_warning)
        if show_warning:
            self._render_warning_notice(result)
        if result.diagnostic_omission:
            omitted = result.diagnostic_omission.findings_count
            details.insert(
                0,
                f"Diagnostic findings were omitted because the response limit was reached ({omitted:,} omitted).",
            )
        elif not details and severity == "error":
            details.append(
                "The cause could not be identified. Open Diagnostic details and report the problem before another attempt."
            )
        self.findings.setPlainText("\n\n".join([title, *details]))
        self.findings.setVisible(
            self.warning_disclosure.isChecked()
            if show_warning
            else bool(details or not badge)
        )
        summary = ""
        if result.operation == "check_vault":
            summary = "This read-only check covers current vault structure and conventions. It does not repair files or prove preservation of source content."
        elif result.publication and result.publication.receipt_verified:
            summary = "Publication verified. The generated vault has not been checked."
        self.result_summary.setText(summary)
        self.result_summary.setVisible(bool(summary))

    def _render_warning_notice(self, result):
        gap_codes = {"absent_payload", "source_gap", "approved_source_gap"}
        codes = {finding.code for finding in result.findings}
        unavailable = bool(codes) and codes <= gap_codes
        published = bool(result.publication and result.publication.receipt_verified)
        text = self._warning_summary_text(
            result,
            unavailable=unavailable,
            has_gaps=bool(codes & gap_codes),
            published=published,
        )
        self.warning_summary.setText("⚠  " + text)
        self.warning_disclosure.setAccessibleName(
            "Review affected files" if unavailable else "Review findings"
        )
        self.warning_disclosure.setVisible(
            bool(result.findings or result.diagnostic_omission)
        )
        self.warning_disclosure.setText(
            ("▾ " if self.warning_disclosure.isChecked() else "▸ ")
            + self.warning_disclosure.accessibleName()
        )

    def _warning_summary_text(self, result, *, unavailable, has_gaps, published):
        if result.diagnostic_omission:
            return "Some findings were omitted. Open Diagnostic details for the available report."
        elif unavailable and result.operation == "inspect":
            return "Source content is unavailable. Conversion will list it in the migration report."
        elif unavailable and published:
            return "The migration report lists unavailable source content."
        elif has_gaps:
            return "Some source content is unavailable. Review the full findings."
        elif not result.findings:
            return "Warning details are unavailable."
        elif result.operation == "check_vault":
            return "Review the issues found in the vault."
        return "Review the reported warnings."

    def _set_result_severity(self, severity):
        if self.result_status_pill.property("severity") == severity:
            return
        for widget in (self.findings, self.result_status_pill, self.result_status):
            widget.setProperty("severity", severity)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self._refresh_result_status_icon(self.appearance_switch.isChecked())

    def _render_result_counts(self, result, severity):
        verified = bool(result.publication and result.publication.receipt_verified)
        checked_vault = result.operation == "check_vault"
        content_counts = result.operation in ("inspect", "convert_reviewed")
        show_metrics = content_counts and (severity != "error" or verified)
        self.result_metrics.setVisible(show_metrics)
        if show_metrics:
            prefix = "Actual" if verified else "Planned"
            for field, name, _, _, value, caption in self._metric_fields:
                count = getattr(result.counts, f"{prefix.lower()}_{field}")
                caption.setText(f"{prefix} {name}")
                availability = "missing" if count is None else "known"
                value.setAccessibleName(f"{prefix} {name}: {result_count(count)}")
                if value.property("availability") != availability:
                    value.setProperty("availability", availability)
                    value.style().unpolish(value)
                    value.style().polish(value)
                value.set_value(result_count(count).capitalize())
        count_summary = ""
        if checked_vault:
            count_summary = "    ".join(
                f"{title}: {result_count(getattr(result.counts, field))}"
                for field, title in VAULT_COUNTS
            )
        elif content_counts and not show_metrics:
            count_summary = "\n".join(self._content_count_details(result, verified))
        self.counts.setText(count_summary)
        self.counts.setVisible(bool(count_summary))
        check_list = [
            CHECK_LABELS.get(check, "additional backend check")
            for check in result.pending
        ]
        extra_counts = (
            self._content_count_details(result, verified) if show_metrics else []
        )
        self.pending.setText(
            "\n".join([*(f"•  {check}" for check in check_list), *extra_counts])
        )
        self.pending_disclosure.setAccessibleName(
            "Pending checks" if check_list else "Count details"
        )
        self.pending_disclosure.setVisible(bool(self.pending.text()))
        self._disclose_pending(self.pending_disclosure.isChecked())

    def _content_count_details(self, result, verified):
        rows = []
        for prefix in ("Planned", "Actual"):
            counts = []
            for field, name, _ in CONTENT_COUNTS:
                value = (
                    getattr(result.counts, f"{prefix.lower()}_{field}")
                    if prefix == "Planned" or verified
                    else None
                )
                counts.append(f"{prefix} {name}: {result_count(value)}")
            rows.append("    ".join(counts))
        return rows

    def _render_recovery(self, mode, publication, published):
        retry = "retry" in self.snapshot.allowed_actions and (
            self.snapshot.retry_operation == "check_vault"
            and mode == 2
            or self.snapshot.retry_operation == "inspect"
            and mode != 2
            or self.snapshot.retry_operation == "convert_reviewed"
            and mode == 0
        )
        emphasize_recovery = (mode == 0 and published) or retry
        self.primary.setVisible(not emphasize_recovery)
        if self.recovery.property("prominent") != emphasize_recovery:
            self.recovery.setProperty("prominent", emphasize_recovery)
            self.recovery.style().unpolish(self.recovery)
            self.recovery.style().polish(self.recovery)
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

    def _render_published_heading(self):
        result = self.snapshot.result
        heading = "Published vault"
        if result is not None and not self.snapshot.feedback:
            severity = result_severity(result)
            if result.operation == "check_vault":
                heading = {
                    "error": "Check could not complete",
                    "warning": "Review vault check",
                }.get(severity, "Vault check")
            elif result.operation == "convert_reviewed":
                heading = {
                    "error": "Follow-up error",
                    "warning": "Vault created with warnings",
                    "success": "Vault created",
                }.get(severity, heading)
        self.heading.setText(heading)
        self.explanation.setText("Publication was verified. Review the results below.")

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
        self.heading.setText(OPERATIONS[mode][2])
        self.explanation.setText(EXPLANATIONS[mode])
        self._render_source(mode)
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
        self.primary.setToolTip("")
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
        self._render_recovery(mode, publication, published)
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
            parent = self.snapshot.parent or ""
            if self.parent_path.text() != parent:
                self.parent_path.setText(parent)
                self.parent_path.setCursorPosition(0)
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
        validating = self._validating_destination()
        self.destination_path.setPlainText(
            self.snapshot.destination
            if self.snapshot.destination and not validating
            else "Complete path unavailable"
            if not validating
            else "Waiting for destination validation…"
        )
        self.destination_path_line.setVisible(
            bool(self.snapshot.destination or validating)
        )
        validation = self.snapshot.destination_validation
        self.validation_status.setText(
            "Checking destination…"
            if validating
            else "Destination looks valid. Final checks run during conversion."
            if validation and validation.outcome == "valid"
            else ""
            if validation
            else "Review the destination and validate a corrected choice before another conversion."
            if publication is not None
            else ""
            if errors
            else "Choose an output parent folder."
        )
        destination_ready = self._destination_ready()
        self.validation_status.setVisible(
            bool(self.validation_status.text()) and not destination_ready
        )
        body_margins = self._body.contentsMargins()
        body_margins.setBottom(10 if destination_ready else 20)
        self._body.setContentsMargins(body_margins)
        self._render_operation_results(mode)
        self._render_api(mode, locked)
        if mode == 0 and published:
            self._render_published_heading()
        self._refresh_footer_icon()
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
                else "Checking destination…"
                if self.tabs.currentIndex() == 0 and self._validating_destination()
                else "Verified vault created. Review the published path and any reported follow-up error."
                if self.snapshot.publication is not None
                and self.snapshot.publication.receipt_verified
                else "Review the destination before another attempt. Publication could not be established."
                if self.snapshot.publication is not None
                and self.snapshot.publication.state == "unknown"
                else (
                    "Destination looks valid. Review source warnings before converting."
                    if self._destination_ready()
                    else "Review source warnings before converting."
                )
                if self._conversion_warnings()
                else "Destination looks valid. Final checks run during conversion."
                if self._destination_ready()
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
