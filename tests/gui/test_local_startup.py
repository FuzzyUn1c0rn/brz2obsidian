import json
import os
import socket
from functools import partial
from pathlib import Path
from threading import Event, get_ident
from time import monotonic

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QAbstractButton, QApplication

from tests.gui.test_destination_window import control
from tests.gui.test_inspection_window import until

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def isolate_appearance_preferences(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData"))


def test_slow_preferences_leave_queued_gui_events_and_newer_edits_responsive(tmp_path):
    from brz2obsidian.application.contracts import SetDestination
    from brz2obsidian_ui.__main__ import LocalApplication
    from brz2obsidian_ui.instance import LocalInstance
    from brz2obsidian_ui.preferences import ParentPreferences
    from brz2obsidian_ui.startup import StartupCoordinator

    class App(QObject):
        aboutToQuit = Signal()

        def quit(self):
            pass

    app = QApplication.instance() or QApplication([])
    loading, release, heartbeat, restored = Event(), Event(), Event(), Event()
    store = ParentPreferences(tmp_path / "preferences")
    store.save(str(tmp_path / "Old parent"))

    class Preferences:
        def load(self):
            loading.set()
            assert release.wait(5)
            result = store.load()
            restored.set()
            return result

        def save(self, parent):
            return store.save(parent)

    local = LocalApplication(
        App(),
        None,
        None,
        coordinator_factory=partial(
            StartupCoordinator,
            instance_factory=lambda root, callback: LocalInstance(
                tmp_path / "instance", callback
            ),
        ),
        preferences=Preferences(),
    )
    try:
        local.start()
        until(app, lambda: local.window is not None and loading.is_set())
        window = local.window
        QTimer.singleShot(0, heartbeat.set)
        window.submit(
            SetDestination(parent_or_null=str(tmp_path / "New parent"), vault_name="")
        )
        until(
            app,
            lambda: (
                heartbeat.is_set()
                and window.snapshot.parent == str(tmp_path / "New parent")
            ),
        )
        assert not restored.is_set()
        updates = []
        window.prepared.connect(updates.append)
        release.set()
        until(app, lambda: restored.is_set() and bool(updates))
        assert window.snapshot.parent == str(tmp_path / "New parent")
        assert window.snapshot.source is None
        assert window.snapshot.result is None
        assert window.snapshot.reviewed is None
        assert window.snapshot.vault is None
    finally:
        release.set()
        local.shutdown()
        if local.window is not None:
            local.window.shutdown()
            local.window.hide()
            local.window.deleteLater()


def test_unavailable_preferences_do_not_bypass_or_prevent_instance_ownership(
    tmp_path, monkeypatch
):
    from brz2obsidian_ui.__main__ import LocalApplication
    from brz2obsidian_ui.instance import InstanceResult
    from brz2obsidian_ui.preferences import ParentPreferences
    from brz2obsidian_ui.startup import StartupCoordinator

    class App(QObject):
        aboutToQuit = Signal()

        def __init__(self):
            super().__init__()
            self.exited = Event()

        def quit(self):
            self.exited.set()

    monkeypatch.setenv("USERPROFILE", str(tmp_path / "Profile"))
    app = QApplication.instance() or QApplication([])
    blocked = tmp_path / "Unavailable preferences"
    blocked.write_text("retained", "utf-8")
    preferences = ParentPreferences(blocked)

    class Activator:
        def activate(self, hwnd):
            return InstanceResult(
                "attention_requested",
                "The app is already open. Select it from the taskbar.",
            )

    coordinator = partial(StartupCoordinator, activator_factory=Activator)
    first_app, second_app = App(), App()
    first = LocalApplication(
        first_app, None, None, preferences=preferences, coordinator_factory=coordinator
    )
    second = LocalApplication(
        second_app, None, None, preferences=preferences, coordinator_factory=coordinator
    )
    try:
        first.start()
        until(
            app,
            lambda: (
                first.window is not None
                and bool(first.window.statusBar().currentMessage())
            ),
        )
        assert first.window.snapshot.parent is None
        assert "could not be read" in first.window.statusBar().currentMessage()
        second.start()
        until(app, second_app.exited.is_set)
        assert second.window is None
        assert first.window.isVisible()
        assert blocked.read_text("utf-8") == "retained"
    finally:
        second.shutdown()
        first.shutdown()
        if first.window is not None:
            first.window.shutdown()
            first.window.hide()
            first.window.deleteLater()


def test_fresh_launch_restores_parent_but_discards_populated_session_and_geometry(
    tmp_path,
):
    from brz2obsidian.application.contracts import (
        InspectCommand,
        SelectSource,
        SelectVault,
        SetDestination,
    )
    from brz2obsidian_ui.__main__ import LocalApplication
    from brz2obsidian_ui.preferences import ParentPreferences

    class App(QObject):
        aboutToQuit = Signal()

    class Coordinator:
        def __init__(self, root, primary, exiting, feedback):
            self.primary = primary

        def begin(self):
            self.primary()

        def window_ready(self, hwnd):
            pass

        def stop_accepting_activation(self):
            pass

        def shutdown(self):
            pass

    app = QApplication.instance() or QApplication([])
    store = ParentPreferences(tmp_path / "Preferences")
    first = LocalApplication(
        App(), None, None, coordinator_factory=Coordinator, preferences=store
    )
    fresh = LocalApplication(
        App(), None, None, coordinator_factory=Coordinator, preferences=store
    )
    try:
        first.start()
        until(app, lambda: first.window is not None)
        source = str((Path(__file__).parents[1] / "fixtures/minimal.brz").absolute())
        first.window.submit(SelectSource(path_or_null=source))
        until(app, lambda: first.window.snapshot.source == source)
        first.window.submit(SelectVault(path_or_null=str(tmp_path)))
        first.window.submit(
            SetDestination(parent_or_null=str(tmp_path), vault_name="Saved name")
        )
        until(
            app,
            lambda: (
                not first.window.snapshot.validation_request_id
                and first.window.snapshot.parent == str(tmp_path)
            ),
        )
        first.window.submit(InspectCommand())
        until(app, lambda: first.window.snapshot.reviewed is not None)
        assert first.window.snapshot.result is not None
        assert first.window.runner.session.diagnostics_page().text
        first.window.resize(555, 600)
        changed_geometry = first.window.size()
        until(app, lambda: store.load().parent == str(tmp_path))
        first.window.shutdown()
        first.window.hide()
        fresh.start()
        until(app, lambda: fresh.window is not None)
        until(app, lambda: fresh.window.snapshot.parent == str(tmp_path))
        snapshot = fresh.window.snapshot
        assert snapshot.source is None and snapshot.vault is None
        assert snapshot.vault_name == ""
        assert snapshot.reviewed is None and snapshot.result is None
        assert fresh.window.runner.session.diagnostics_page().text == ""
        assert fresh.window.size() != changed_geometry
    finally:
        for local in (first, fresh):
            local.shutdown()
            if local.window is not None:
                local.window.shutdown()
                local.window.hide()
                local.window.deleteLater()


def test_appearance_relaunch_waits_for_the_final_queued_choice(tmp_path, monkeypatch):
    from brz2obsidian_ui.__main__ import LocalApplication
    from brz2obsidian_ui.instance import InstanceResult, LocalInstance
    from brz2obsidian_ui.preferences import ParentPreferences, application_data
    from brz2obsidian_ui.startup import StartupCoordinator

    class App(QObject):
        aboutToQuit = Signal()

        def __init__(self):
            super().__init__()
            self.exited = Event()

        def quit(self):
            self.exited.set()

    parent = str(tmp_path / "Remembered parent")
    directory = application_data()
    store = ParentPreferences(directory)
    assert store.save(parent).feedback is None
    preference = directory / "appearance.json"
    first_save, allow_save, repeated_activation = Event(), Event(), Event()
    read_threads, write_threads = set(), set()
    open_path, replace, connect = Path.open, os.replace, socket.create_connection
    activation_attempted, old_window_activated = Event(), Event()

    def observe_read(path, *args, **kwargs):
        if path == preference:
            read_threads.add(get_ident())
        return open_path(path, *args, **kwargs)

    def delay_first_save(source, destination):
        if destination == preference:
            write_threads.add(get_ident())
            if not first_save.is_set():
                first_save.set()
                assert allow_save.wait(10)
        replace(source, destination)

    def observe_activation(*args, **kwargs):
        if activation_attempted.is_set():
            repeated_activation.set()
        activation_attempted.set()
        return connect(*args, **kwargs)

    monkeypatch.setattr(Path, "open", observe_read)
    monkeypatch.setattr(os, "replace", delay_first_save)
    monkeypatch.setattr(socket, "create_connection", observe_activation)

    class Activator:
        def activate(self, hwnd):
            old_window_activated.set()
            return InstanceResult("activated")

    app = QApplication.instance() or QApplication([])
    coordinator = partial(
        StartupCoordinator,
        instance_factory=lambda root, callback: LocalInstance(
            tmp_path / "instance", callback
        ),
        activator_factory=Activator,
    )
    launches = [
        LocalApplication(App(), None, None, coordinator_factory=coordinator)
        for _ in range(3)
    ]
    first, reopened, fresh = launches

    def open_window(local, expected_dark):
        local.start()
        until(app, lambda: local.window is not None)
        window = local.window
        action = "Switch to Light mode" if expected_dark else "Switch to Dark mode"
        switch = control(window, QAbstractButton, action)
        assert window.isVisible() and switch.isChecked() is expected_dark
        until(app, lambda: window.snapshot.parent == parent)
        return switch

    def close_window(local):
        local.window.close()
        until(app, lambda: not local.window.isVisible())
        local.app.aboutToQuit.emit()

    try:
        first_switch = open_window(first, expected_dark=False)
        for _ in range(4):
            first_switch.click()
        until(app, first_save.is_set)
        close_window(first)

        reopened.start()
        until(app, lambda: repeated_activation.is_set() or reopened.app.exited.is_set())
        past_normal_retry = monotonic() + 2.5
        until(
            app, lambda: reopened.notice is not None or monotonic() >= past_normal_retry
        )
        assert not reopened.app.exited.is_set()
        assert not old_window_activated.is_set()
        assert reopened.notice is None
        assert reopened.window is None
        allow_save.set()
        until(app, lambda: reopened.window is not None)
        reopened_switch = control(
            reopened.window, QAbstractButton, "Switch to Dark mode"
        )
        assert reopened.window.isVisible() and not reopened_switch.isChecked()
        until(app, lambda: reopened.window.snapshot.parent == parent)
        with open_path(preference, encoding="utf-8") as stream:
            assert json.load(stream) == {"appearance": "light"}

        reopened_switch.click()
        close_window(reopened)
        open_window(fresh, expected_dark=True)
        assert store.load().parent == parent
        assert read_threads and write_threads
        assert get_ident() not in read_threads | write_threads
    finally:
        allow_save.set()
        for local in reversed(launches):
            local.shutdown(wait=True)
            if local.window is not None:
                local.window.shutdown()
                local.window.hide()
                local.window.deleteLater()
