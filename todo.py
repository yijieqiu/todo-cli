"""todo — a fast, portable personal task tracker (single-file, stdlib only)."""
from __future__ import annotations

import json
import os
import secrets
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


def _new_id(existing: set[str]) -> str:
    while True:
        candidate = secrets.token_hex(3)  # 6 hex chars
        if candidate.isdigit():
            continue  # all-digit ids would collide with positional refs
        if candidate not in existing:
            return candidate


class StorageError(Exception):
    """A data file could not be parsed; message is a clean one-liner."""


class Storage:
    def __init__(self, home: Path):
        self.home = home
        self.active_path = home / "tasks.json"
        self.done_path = home / "done.json"

    def _read(self, path: Path) -> list[Task]:
        if not path.exists():
            return []
        try:
            raw = json.loads(path.read_text() or "[]")
        except json.JSONDecodeError as e:
            raise StorageError(
                f"{path.name}: invalid JSON at line {e.lineno}, column {e.colno} "
                f"({e.msg}). Fix the file or restore it from git; "
                f"the file has not been modified."
            ) from e
        return [Task.from_dict(d) for d in raw]

    def _write(self, path: Path, tasks: list[Task]) -> None:
        # Atomic: a crash mid-write must never corrupt the data file.
        payload = json.dumps([t.to_dict() for t in tasks], indent=2) + "\n"
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(payload)
        os.replace(tmp, path)

    def _existing_ids(self) -> set[str]:
        return {t.id for t in self._read(self.active_path) + self._read(self.done_path)}

    def add(self, task: Task) -> Task:
        active = self._read(self.active_path)
        if not task.id:
            task.id = _new_id(self._existing_ids())
        if not task.created_at:
            task.created_at = now_iso()
        active.append(task)
        self._write(self.active_path, active)
        return task

    def list_incomplete(self) -> list[Task]:
        return self._read(self.active_path)

    def list_all(self) -> list[Task]:
        return self._read(self.active_path) + self._read(self.done_path)

    def get(self, task_id: str) -> Task | None:
        for t in self.list_all():
            if t.id == task_id:
                return t
        return None
