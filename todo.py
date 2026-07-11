"""todo — a fast, portable personal task tracker (single-file, stdlib only)."""
from __future__ import annotations

import os
import sys
import tomllib
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

DEFAULT_TOP_N = 3


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def todo_home() -> Path:
    raw = os.environ.get("TODO_HOME")
    home = Path(raw).expanduser() if raw else Path.home() / ".todo"
    home.mkdir(parents=True, exist_ok=True)
    return home


@dataclass
class Config:
    top_n: int = DEFAULT_TOP_N
    editor: str | None = None
    date_format: str | None = None


def load_config(home: Path) -> Config:
    path = home / "config.toml"
    if not path.exists():
        return Config()
    try:
        data = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as e:
        print(f"warning: {path.name}: {e} — using defaults", file=sys.stderr)
        return Config()
    return Config(
        top_n=int(data.get("top_n", DEFAULT_TOP_N)),
        editor=data.get("editor"),
        date_format=data.get("date_format"),
    )


@dataclass
class Task:
    id: str
    title: str
    project: str | None = None
    due: str | None = None
    notes: str | None = None
    created_at: str = ""
    completed_at: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Task":
        return cls(
            id=d["id"],
            title=d["title"],
            project=d.get("project"),
            due=d.get("due"),
            notes=d.get("notes"),
            created_at=d.get("created_at", ""),
            completed_at=d.get("completed_at"),
        )
