import os
from pathlib import Path
from threading import Event
from time import monotonic

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAccessible, QFontDatabase, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabBar,
    QWidget,
)

from tests.gui.test_conversion_window import window_text
from tests.gui.test_destination_window import control

pytestmark = pytest.mark.gui


def until(app, condition):
    deadline = monotonic() + 10
    while not condition():
        app.processEvents()
        if monotonic() > deadline:
            pytest.fail("GUI condition did not complete")


def assert_header_divider(header, tabs, divider, accent):
    image = QImage(header.size(), QImage.Format.Format_RGB32)
    header.render(image)
    active = tabs.tabRect(tabs.currentIndex()).translated(tabs.pos())
    bottom = image.height() - 1
    for x in range(image.width()):
        expected = accent if active.left() <= x <= active.right() else divider
        assert image.pixelColor(x, bottom).name() == expected, x
    for y in range(bottom - 2, bottom + 1):
        assert image.pixelColor(active.center().x(), y).name() == accent


@pytest.mark.parametrize("anchor", ("middle", "bottom"))
def test_shared_switch_changes_appearance_in_place_at_minimum_size(anchor):
    from brz2obsidian_ui.window import MainWindow

    app = QApplication.instance() or QApplication([])
    font_id = None
    if os.name == "nt":
        font_id = QFontDatabase.addApplicationFont(
            str(Path(os.environ["WINDIR"]) / "Fonts" / "segoeui.ttf")
        )
        assert font_id >= 0
    window = MainWindow()
    try:
        window.show()
        app.processEvents()
        header = window.findChild(QWidget, "header")
        tabs = header.findChild(QTabBar)
        switch = control(header, QAbstractButton, "Switch to Dark mode")
        accessible = QAccessible.queryAccessibleInterface(switch)
        surround = window.findChild(QWidget, "surround")
        brand = next(
            item
            for item in header.findChildren(QLabel)
            if item.text() == "brz2obsidian"
        )
        assert brand.mapTo(header, brand.rect().topRight()).x() < tabs.geometry().left()
        assert tabs.geometry().right() < switch.geometry().left()
        assert (
            tabs.geometry().top()
            <= switch.geometry().center().y()
            <= tabs.geometry().bottom()
        )
        assert [tabs.tabText(index) for index in range(tabs.count())] == [
            "Convert",
            "Inspect",
            "Check vault",
            "Update vault",
        ]
        assert all(not tabs.tabIcon(index).isNull() for index in range(tabs.count()))
        heading = next(
            item
            for item in surround.findChildren(QLabel)
            if item.text() == "Create a vault"
        )
        assert (
            header.mapTo(window, header.rect().bottomLeft()).y()
            < heading.mapTo(window, heading.rect().topLeft()).y()
        )
        assert_header_divider(header, tabs, "#e6e4ef", "#6443d6")
        window.resize(window.minimumSize())
        app.processEvents()
        tabs.setFocus()
        for index in (1, 2, 3, 0):
            if index:
                QTest.keyClick(tabs, Qt.Key.Key_Right)
            else:
                tabs.setCurrentIndex(index)
            assert tabs.currentIndex() == index
            assert switch.isVisible() and switch.isEnabled()

        edit = control(window, QLineEdit, "Vault name")
        edit.setFocus()
        QTest.keyClicks(edit, "Selected name")
        until(app, lambda: window.snapshot.vault_name == "Selected name")
        edit.setFocus()
        edit.setSelection(0, 8)
        app.processEvents()
        scroll = next(
            area for area in window.findChildren(QScrollArea) if area.isVisible()
        ).verticalScrollBar()
        at_bottom = anchor == "bottom"
        scroll.setValue(scroll.maximum() if at_bottom else scroll.maximum() // 2)
        position = scroll.value()
        assert position > 0
        before = window.snapshot

        assert switch.text() == "" and not switch.icon().isNull()
        assert accessible.text(QAccessible.Text.Name) == "Switch to Dark mode"
        assert header.width() // 2 < switch.geometry().right() < header.width()
        assert switch.geometry().bottom() < tabs.geometry().top()
        assert tabs.tabRect(tabs.count() - 1).right() < tabs.width()
        assert not accessible.state().checked
        assert surround.grab().toImage().pixelColor(2, 2).name() == "#ffffff"

        QTest.mouseClick(switch, Qt.MouseButton.LeftButton)
        app.processEvents()
        assert accessible.state().checked
        assert accessible.text(QAccessible.Text.Name) == "Switch to Light mode"
        assert surround.grab().toImage().pixelColor(2, 2).name() == "#1a1923"
        assert_header_divider(header, tabs, "#343341", "#b6a1ff")
        assert tabs.currentIndex() == 0 and window.snapshot == before
        assert scroll.value() == (scroll.maximum() if at_bottom else position)
        assert edit.hasFocus() and edit.selectedText() == "Selected"

        switch.setFocus(Qt.FocusReason.TabFocusReason)
        app.processEvents()
        scroll.setValue(scroll.maximum() if at_bottom else position)
        QTest.keyClick(switch, Qt.Key.Key_Space)
        app.processEvents()
        assert switch.hasFocus()
        assert not accessible.state().checked
        assert accessible.text(QAccessible.Text.Name) == "Switch to Dark mode"
        assert surround.grab().toImage().pixelColor(2, 2).name() == "#ffffff"
        assert tabs.currentIndex() == 0 and window.snapshot == before
        assert scroll.value() == (scroll.maximum() if at_bottom else position)
    finally:
        window.shutdown()
        window.hide()
        window.deleteLater()
        if font_id is not None:
            QFontDatabase.removeApplicationFont(font_id)


def test_switch_keeps_active_inspection_and_completed_findings():
    from brz2obsidian.application.contracts import (
        InspectCommand,
        SelectSource,
        WorkerResponse,
    )
    from brz2obsidian.application.operations import inspect
    from brz2obsidian.application.transport import Terminal
    from brz2obsidian_ui.window import MainWindow

    source = (Path(__file__).parents[1] / "fixtures/minimal.brz").absolute()
    result = inspect(source)
    running, release = Event(), Event()

    class Supervisor:
        def run(self, request):
            running.set()
            assert release.wait(10)
            return Terminal(
                phase="completed",
                process_status=0,
                response=WorkerResponse(
                    request_id=request.request_id, operation="inspect", result=result
                ),
            )

    app = QApplication.instance() or QApplication([])
    window = MainWindow(supervisor=Supervisor())
    try:
        window.show()
        tabs = window.findChild(QTabBar)
        tabs.setCurrentIndex(1)
        window.submit(SelectSource(path_or_null=str(source)))
        until(app, lambda: window.snapshot.source == str(source))
        window.submit(InspectCommand())
        until(app, lambda: running.is_set() and not tabs.isEnabled())
        active = window.snapshot
        switch = control(window, QAbstractButton, "Switch to Dark mode")

        assert switch.isEnabled() and switch.isVisible()
        assert "Inspecting archive" in window_text(window)
        switch.click()
        assert switch.isChecked() and window.snapshot == active
        assert "Inspecting archive" in window_text(window)
        release.set()
        until(app, lambda: window.snapshot.reviewed is not None)
        completed = window.snapshot
        findings = window_text(window)
        assert "No warnings" in findings

        switch.click()
        assert not switch.isChecked()
        assert tabs.currentIndex() == 1 and window.snapshot == completed
        assert window_text(window) == findings
    finally:
        release.set()
        window.shutdown()
        window.hide()
        window.deleteLater()


@pytest.mark.parametrize(
    "outcome,title",
    [
        ("clean", "No warnings"),
        ("warnings", "Source warnings"),
        ("refused", "Inspection could not continue"),
        ("failed", "Inspection could not complete"),
    ],
)
def test_injected_safe_outcomes_and_async_picker_cancellation(outcome, title):
    from brz2obsidian.application.contracts import (
        InspectCommand,
        SelectSource,
        WorkerResponse,
    )
    from brz2obsidian.application.operations import inspect
    from brz2obsidian.application.transport import Terminal
    from brz2obsidian_ui.window import MainWindow

    app = QApplication.instance() or QApplication([])
    source = (Path(__file__).parents[1] / "fixtures/minimal.brz").absolute()
    original = inspect(source)
    result = original.model_copy(
        update={
            "outcome": outcome,
            "status": "inspection_" + outcome,
            "reviewed": original.reviewed.model_copy(update={"outcome": outcome})
            if outcome in ("clean", "warnings")
            else None,
        }
    )

    class InjectedRunner:
        def run(self, request):
            return Terminal(
                phase="completed",
                process_status=0
                if outcome == "clean"
                else 2
                if outcome == "warnings"
                else 1,
                response=WorkerResponse(
                    request_id=request.request_id, operation="inspect", result=result
                ),
            )

    class AsyncPicker:
        def choose_source(self, callback):
            QTimer.singleShot(0, lambda: callback(None))

    window = MainWindow(supervisor=InjectedRunner(), dialogs=AsyncPicker())
    window.show()
    window.submit(SelectSource(path_or_null=str(source)))
    until(app, lambda: window.snapshot.source == str(source))
    window.submit(InspectCommand())
    until(app, lambda: window.snapshot.result is not None)
    displayed = window_text(window)
    assert title in displayed
    if outcome in ("clean", "warnings"):
        status = next(
            widget
            for widget in window.findChildren(QLabel)
            if widget.isVisible() and widget.text() == title
        )
        assert status.accessibleName() == (
            "Inspection completed — ready for review"
            if outcome == "clean"
            else "Inspection completed — source warnings"
        )
        pending = control(window, QPushButton, "Pending checks")
        assert pending.isVisible() and not pending.isChecked()
        pending.click()
        displayed = window_text(window)
        assert "checking the generated vault" in displayed
    assert "Actual notes: unavailable" in displayed
    retained = window.snapshot.result
    window.choose_source()
    app.processEvents()
    assert window.snapshot.result is retained
    assert not window.diagnostics_expanded
    window.findChild(QPushButton, "diagnosticDisclosure").click()
    assert "Authored body" not in window.findChild(QPlainTextEdit).toPlainText()
    window.close()
    until(app, lambda: not window.isVisible())
    window.shutdown()
