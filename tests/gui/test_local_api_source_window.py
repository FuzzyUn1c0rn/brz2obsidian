"""Observable source controls with real worker and independently served HTTP."""

import os
from threading import Event
from time import monotonic

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QLineEdit,
    QPushButton,
    QToolButton,
)

from tests.support.local_api import BRAIN, KEY, api_server

pytestmark = pytest.mark.gui


def until(app, condition):
    deadline = monotonic() + 15
    while not condition():
        app.processEvents()
        if monotonic() > deadline:
            pytest.fail("API GUI condition did not complete")


def control(window, kind, name):
    return next(w for w in window.findChildren(kind) if w.accessibleName() == name)


def source_choice(window, name):
    choice = control(window, QToolButton, name)
    assert choice.isVisible()
    return choice


def test_advanced_defaults_validation_and_delayed_listing_stay_responsive(monkeypatch):
    from brz2obsidian_ui.window import MainWindow

    monkeypatch.setenv("THE_BRAIN_LOCAL_API_KEY", KEY)
    app = QApplication.instance() or QApplication([])
    entered, release = Event(), Event()
    with api_server() as (api, address):

        def delayed(_query):
            entered.set()
            release.wait(10)
            return 200, []

        api.overrides["/api/brains"] = delayed
        window = MainWindow()
        window.show()
        try:
            kind = source_choice(window, "Local API")
            archive = source_choice(window, "BRZ archive")
            assert archive.isChecked() and not kind.isChecked()
            kind.click()
            until(app, lambda: window.snapshot.source_kind == "local-api")
            assert kind.isChecked() and not archive.isChecked()
            control(window, QLineEdit, "Local API address").setText(address)
            advanced = control(window, QPushButton, "Advanced API limits")
            assert not control(window, QLineEdit, "Initial result limit").isVisible()
            advanced.click()
            assert control(window, QLineEdit, "Initial result limit").text() == "5000"
            assert control(window, QLineEdit, "Total search seconds").text() == "300"
            assert (
                control(window, QLineEdit, "Maximum search response bytes").text()
                == "128000000"
            )
            maximum = control(
                window, QLineEdit, "Maximum results (blank disables ceiling)"
            )
            assert maximum.text() == ""
            maximum.setText("-1")
            until(app, lambda: window.snapshot.api_config is None)
            refresh = control(window, QPushButton, "Refresh accessible Brains")
            assert not refresh.isEnabled()
            maximum.clear()
            until(app, lambda: window.snapshot.api_config is not None)
            refresh.click()
            until(
                app,
                lambda: (
                    entered.is_set() and window.snapshot.busy_operation == "list_brains"
                ),
            )
            assert not refresh.isEnabled()
            assert not kind.isEnabled() and not archive.isEnabled()
            assert not control(
                window, QLineEdit, "Maximum total capture bytes"
            ).isEnabled()
            heartbeat = []
            QTimer.singleShot(0, lambda: heartbeat.append(True))
            until(app, lambda: heartbeat)
            release.set()
            until(app, lambda: window.snapshot.brain_list_status == "empty")
            assert refresh.isEnabled()
            assert window.snapshot.source_selection is None
            assert "not an atomic snapshot" in window.api_consistency.text()
            assert "Conversion acquires again" in window.api_consistency.text()
            archive.click()
            until(app, lambda: window.snapshot.source_kind == "brz")
            assert archive.isChecked() and not kind.isChecked()
            assert control(window, QPushButton, "Choose source archive").isVisible()
        finally:
            release.set()
            window.shutdown()
            window.deleteLater()


def test_real_worker_gui_publishes_only_after_api_review_and_destination(
    tmp_path, monkeypatch
):
    import json

    from brz2obsidian_ui.window import MainWindow
    from tests.local_acceptance.api_icon_inputs import bmp
    from tests.sources.test_local_api_images_v3 import ICON, IcoIconApi
    from tests.support.local_api import HOME

    monkeypatch.setenv("THE_BRAIN_LOCAL_API_KEY", KEY)
    app = QApplication.instance() or QApplication([])
    fixture = bmp()
    with api_server(IcoIconApi(fixture["raw"])) as (_, address):
        window = MainWindow()
        window.show()
        try:
            source_choice(window, "Local API").click()
            until(app, lambda: window.snapshot.source_kind == "local-api")
            control(window, QLineEdit, "Local API address").setText(address)
            until(app, lambda: window.snapshot.api_config.api_url == address)
            control(window, QPushButton, "Refresh accessible Brains").click()
            until(app, lambda: window.snapshot.brain_list_status == "ready")
            control(window, QComboBox, "Accessible Brains").setCurrentIndex(1)
            until(app, lambda: window.snapshot.source_selection is not None)
            control(window, QPushButton, "Inspect Brain").click()
            until(app, lambda: window.snapshot.reviewed is not None)
            assert window.snapshot.reviewed.profile_version == "5"
            window.parent_selected(str(tmp_path))
            name = control(window, QLineEdit, "Vault name")
            QTest.keyClicks(name, "API GUI vault")
            until(app, lambda: "convert" in window.snapshot.allowed_actions)
            control(window, QPushButton, "Convert").click()
            until(app, lambda: window.snapshot.publication is not None)
            assert window.snapshot.publication.receipt_verified
            assert window.snapshot.result.status == "conversion_created"
            vault = tmp_path / "API GUI vault"
            record = json.loads((vault / "migration-record.json").read_bytes())
            assert record["profile_version"] == "5"
            asset = next(a for a in record["asset_targets"] if a["asset_id"] == ICON)
            assert (asset["owner"], asset["role"], asset["original_name"]) == (
                HOME,
                "icon",
                "Icon.png",
            )
            assert (asset["actual_length"], asset["actual_sha256"]) == (
                fixture["length"],
                fixture["sha256"],
            )
            assert (vault / asset["relative_path"]).read_bytes() == fixture["raw"]
            assert KEY not in window.snapshot.model_dump_json()
        finally:
            window.shutdown()
            window.deleteLater()


def test_failed_api_refresh_shows_safe_guidance_and_retries_same_selection(monkeypatch):
    from brz2obsidian_ui.window import MainWindow

    monkeypatch.setenv("THE_BRAIN_LOCAL_API_KEY", KEY)
    app = QApplication.instance() or QApplication([])
    with api_server() as (api, address):
        window = MainWindow()
        window.show()
        try:
            source_choice(window, "Local API").click()
            until(app, lambda: window.snapshot.source_kind == "local-api")
            control(window, QLineEdit, "Local API address").setText(address)
            until(app, lambda: window.snapshot.api_config.api_url == address)
            refresh = control(window, QPushButton, "Refresh accessible Brains")
            refresh.click()
            until(app, lambda: window.snapshot.brain_list_status == "ready")
            control(window, QComboBox, "Accessible Brains").setCurrentIndex(1)
            until(app, lambda: window.snapshot.source_selection is not None)
            api.overrides["/api/brains"] = (401, b"REMOTE_SERVICE_TOKEN_CANARY")
            refresh.click()
            until(app, lambda: window.snapshot.brain_list_status == "failed")
            assert window.snapshot.source_selection.brain_id == BRAIN
            assert not control(window, QPushButton, "Inspect Brain").isEnabled()
            assert "denied access" in window.findings.toPlainText()
            assert (
                "CANARY"
                not in window.findings.toPlainText() + window.snapshot.model_dump_json()
            )
            del api.overrides["/api/brains"]
            refresh.click()
            until(app, lambda: window.snapshot.brain_list_status == "ready")
            assert window.snapshot.source_selection.brain_id == BRAIN
            assert control(window, QPushButton, "Inspect Brain").isEnabled()
        finally:
            window.shutdown()
            window.deleteLater()
