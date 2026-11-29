"""Per-user desktop preferences. Call these file operations off the Qt thread."""

import json
import ntpath
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


def application_data() -> Path | None:
    """Use Windows' user-local app-data area; never fall back to the checkout."""
    location = _absolute_directory(os.environ.get("LOCALAPPDATA"))
    return location / "brz2obsidian" if location is not None else None


def _absolute_directory(value: Path | str | None) -> Path | None:
    if value is None:
        return None
    try:
        path = Path(value)
    except TypeError, ValueError:
        return None
    if not path.is_absolute() or ntpath.isreserved(path):
        return None
    drive = path.drive
    if len(drive) == 2 and drive[1] == ":":
        if drive[0] not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
            return None
    elif not drive.startswith("\\\\") or ":" in drive:
        return None
    if any(character in '<>|?"*' or ord(character) < 32 for character in drive):
        return None
    return path


def _read_preference(directory: Path, name: str) -> object:
    if directory.exists() and not directory.is_dir():
        raise ValueError("Invalid preference directory")
    with (directory / name).open("rb") as stream:
        raw = stream.read(32769)
    if len(raw) > 32768:
        raise ValueError("Oversized preference")
    return json.loads(raw.decode("utf-8"))


def _write_preference(directory: Path, name: str, value: dict[str, str]) -> None:
    temporary = None
    try:
        directory.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(value, ensure_ascii=False)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, directory / name)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


@dataclass(frozen=True)
class PreferenceResult:
    parent: str | None = None
    feedback: str | None = None


class ParentPreferences:
    """Read and write the original output-folder preference format."""

    def __init__(self, directory: Path | None):
        self.directory = _absolute_directory(directory)

    def load(self) -> PreferenceResult:
        if self.directory is None:
            return PreferenceResult(feedback="Output folder preference is unavailable.")
        try:
            value = _read_preference(self.directory, "preferences.json")
            if (
                not isinstance(value, dict)
                or set(value) != {"output_parent"}
                or not isinstance(value["output_parent"], str)
                or not Path(value["output_parent"]).is_absolute()
            ):
                raise ValueError("Invalid preference")
            return PreferenceResult(parent=value["output_parent"])
        except FileNotFoundError:
            return PreferenceResult()
        except OSError, ValueError, UnicodeError:
            return PreferenceResult(
                feedback="The saved output folder could not be read. Choose a folder."
            )

    def save(self, parent: str) -> PreferenceResult:
        try:
            if self.directory is None or not Path(parent).is_absolute():
                raise ValueError("Unavailable preference location")
            _write_preference(
                self.directory, "preferences.json", {"output_parent": parent}
            )
            return PreferenceResult(parent=parent)
        except OSError, ValueError:
            return PreferenceResult(
                feedback="The output folder could not be remembered for the next launch."
            )


@dataclass(frozen=True)
class AppearanceResult:
    dark_mode: bool = False
    feedback: str | None = None


class AppearancePreferences:
    def __init__(self, directory: Path | None):
        self.directory = _absolute_directory(directory)

    def load(self) -> AppearanceResult:
        if self.directory is None:
            return AppearanceResult(
                feedback="The saved appearance is unavailable. Using Light mode."
            )
        try:
            value = _read_preference(self.directory, "appearance.json")
            if (
                not isinstance(value, dict)
                or set(value) != {"appearance"}
                or value["appearance"] not in ("light", "dark")
            ):
                raise ValueError("Invalid appearance preference")
            return AppearanceResult(dark_mode=value["appearance"] == "dark")
        except FileNotFoundError:
            return AppearanceResult()
        except OSError, ValueError, RecursionError:
            return AppearanceResult(
                feedback="The saved appearance could not be read. Using Light mode."
            )

    def save(self, dark_mode: bool) -> str | None:
        try:
            if self.directory is None:
                raise ValueError("Unavailable preference location")
            _write_preference(
                self.directory,
                "appearance.json",
                {"appearance": "dark" if dark_mode else "light"},
            )
        except OSError, ValueError:
            return "The appearance could not be remembered for the next launch."
        return None
