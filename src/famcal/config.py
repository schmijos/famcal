import tomllib
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from famcal.render import PALETTE

REPO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Calendar:
    name: str
    source: str
    color: str

    def read(self) -> bytes:
        if self.source.startswith(("http://", "https://")):
            with urllib.request.urlopen(self.source, timeout=30) as response:
                return response.read()
        return Path(self.source).read_bytes()


@dataclass(frozen=True)
class Config:
    title: str
    tz: ZoneInfo
    calendars: list[Calendar]
    todos: list[str]


def default_path() -> Path:
    own = REPO / "config.toml"
    return own if own.exists() else REPO / "config.demo.toml"


def load(path: Path) -> Config:
    data = tomllib.loads(path.read_text())
    calendars = [_calendar(entry, path.parent) for entry in data.get("calendars", [])]
    if not calendars:
        raise ValueError(f"{path}: no [[calendars]] configured")
    return Config(
        title=data.get("title", "Kalender"),
        tz=ZoneInfo(data.get("timezone", "Europe/Zurich")),
        calendars=calendars,
        todos=list(data.get("todos", [])),
    )


def _calendar(entry: dict, base: Path) -> Calendar:
    name = entry.get("name", "?")
    color = entry.get("color", "black")
    if color not in PALETTE or color == "white":
        choices = ", ".join(c for c in PALETTE if c != "white")
        raise ValueError(f"calendar {name!r}: colour {color!r} is not one of {choices}")
    source = entry.get("url")
    if not source:
        raise ValueError(f"calendar {name!r}: url missing")
    if not source.startswith(("http://", "https://")):
        source = str((base / source).resolve())
    return Calendar(name, source, color)
