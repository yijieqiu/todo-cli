"""todo — a fast, portable personal task tracker (single-file, stdlib only)."""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta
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

    def reorder(self, ordered_ids: list[str]) -> None:
        by_id = {t.id: t for t in self._read(self.active_path)}
        self._write(self.active_path, [by_id[i] for i in ordered_ids if i in by_id])

    def remove(self, task_id: str) -> Task | None:
        active = self._read(self.active_path)
        removed = next((t for t in active if t.id == task_id), None)
        if removed is not None:
            self._write(self.active_path, [t for t in active if t.id != task_id])
        return removed

    def update(self, task_id: str, **fields) -> Task | None:
        active = self._read(self.active_path)
        target = None
        for t in active:
            if t.id == task_id:
                target = t
                for k, v in fields.items():
                    if k in {"title", "project", "due", "notes"}:
                        setattr(t, k, v)
        if target is not None:
            self._write(self.active_path, active)
        return target

    def complete(self, task_id: str) -> Task | None:
        active = self._read(self.active_path)
        target = next((t for t in active if t.id == task_id), None)
        if target is None:
            return None
        target.completed_at = now_iso()
        # Append to done FIRST (crash-safe), then remove from active.
        self._write(self.done_path, self._read(self.done_path) + [target])
        self._write(self.active_path, [t for t in active if t.id != task_id])
        return target

    def clear_done(self) -> int:
        count = len(self._read(self.done_path))
        self._write(self.done_path, [])
        return count

    def get_active(self, task_id: str) -> Task | None:
        return next((t for t in self._read(self.active_path) if t.id == task_id), None)

    def uncomplete(self, task_id: str | None = None) -> Task | None:
        done = self._read(self.done_path)
        if task_id is None:
            target = done[-1] if done else None
        else:
            target = next((t for t in done if t.id == task_id), None)
        if target is None:
            return None
        target.completed_at = None
        # Destination first (crash-safe): append to active, then remove from done.
        self._write(self.active_path, self._read(self.active_path) + [target])
        self._write(self.done_path, [t for t in done if t.id != target.id])
        return target


_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun",
     "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}


def parse_date(token: str, today: date | None = None) -> str | None:
    today = today or date.today()
    t = token.strip().lower()
    if not t:
        return None
    if t == "today":
        return today.isoformat()
    if t == "tomorrow":
        return (today + timedelta(days=1)).isoformat()
    # ISO YYYY-MM-DD
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
        try:
            return date.fromisoformat(t).isoformat()
        except ValueError:
            return None
    # <monthabbrev><day>, e.g. jul10
    m = re.fullmatch(r"([a-z]{3})\s*(\d{1,2})", t)
    if m and m.group(1) in _MONTHS:
        month, day = _MONTHS[m.group(1)], int(m.group(2))
        try:
            candidate = date(today.year, month, day)
        except ValueError:
            return None
        if candidate < today:
            candidate = date(today.year + 1, month, day)
        return candidate.isoformat()
    return None


def parse_capture(text: str, due_flag: str | None = None,
                  project_flag: str | None = None,
                  today: date | None = None) -> Task:
    due: str | None = None
    if due_flag is not None:
        due = parse_date(due_flag, today)
        if due is None:
            raise ValueError(
                f"Invalid date: {due_flag!r} "
                f"(expected YYYY-MM-DD, jul10, today, or tomorrow)")
    return Task(id="", title=text.strip(), project=project_flag, due=due)


# Registry of functions that add subparsers; later tasks append to it.
_SUBCOMMANDS: list = []


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="todo", description="Fast personal task tracker.")
    sub = parser.add_subparsers(dest="command")
    for register in _SUBCOMMANDS:
        register(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(argv)
    home = todo_home()
    config = load_config(home)
    storage = Storage(home)
    func = getattr(args, "func", None)
    try:
        if func is None:
            # No subcommand: Task 7 wires this to the display flow.
            if _default_handler is not None:
                return _default_handler(args, storage, config)
            parser.print_usage()
            return 0
        return func(args, storage, config)
    except StorageError as e:
        print(f"error: {e}")
        return 1


# Task 7 sets this to the `top` handler so bare `todo` shows the top N.
_default_handler = None


def format_task_line(index: int, task: Task) -> str:
    parts = [f"{index}. {task.title}"]
    if task.project:
        parts.append(f"#{task.project}")
    if task.due:
        parts.append(f"due {task.due}")
    if task.notes:
        parts.append("+notes")
    return "   ".join(parts)


def write_last_shown(home: Path, ids: list[str]) -> None:
    (home / ".last_shown.json").write_text(json.dumps(ids))


def read_last_shown(home: Path) -> list[str]:
    path = home / ".last_shown.json"
    return json.loads(path.read_text()) if path.exists() else []


def cmd_top(args, storage, config) -> int:
    n = getattr(args, "n", None) or config.top_n
    tasks = storage.list_incomplete()[:n]
    if not tasks:
        print("No tasks.")
        write_last_shown(storage.home, [])
        return 0
    for i, task in enumerate(tasks, start=1):
        print(format_task_line(i, task))
    write_last_shown(storage.home, [t.id for t in tasks])
    return 0


def _register_top(sub):
    p = sub.add_parser("top", help="Show the top N highest-priority tasks.")
    p.add_argument("n", nargs="?", type=int, default=None, help="How many to show.")
    p.set_defaults(func=cmd_top)


_SUBCOMMANDS.append(_register_top)
_default_handler = cmd_top


def resolve_ref(storage, ref: str) -> Task | None:
    if ref.isdigit():
        ids = read_last_shown(storage.home)
        pos = int(ref)
        if 1 <= pos <= len(ids):
            return storage.get_active(ids[pos - 1])
        return None
    return storage.get_active(ref)


def cmd_add(args, storage, config) -> int:
    try:
        task = parse_capture(args.text, due_flag=args.due,
                             project_flag=args.project)
    except ValueError as e:
        print(str(e))
        return 1
    stored = storage.add(task)
    print(f"Added [{stored.id}] {stored.title}")
    return 0


def _register_add(sub):
    p = sub.add_parser("add", help="Capture a new task.")
    p.add_argument("text", help="Task title (stored verbatim).")
    p.add_argument("--due", default=None)
    p.add_argument("--project", default=None)
    p.set_defaults(func=cmd_add)


_SUBCOMMANDS.append(_register_add)


def cmd_done(args, storage, config) -> int:
    task = resolve_ref(storage, args.ref)
    if task is None:
        print(f"No such task: {args.ref}")
        return 1
    storage.complete(task.id)
    print(f"Done: {task.title}")
    return 0


def cmd_rm(args, storage, config) -> int:
    task = resolve_ref(storage, args.ref)
    if task is None:
        print(f"No such task: {args.ref}")
        return 1
    if not args.yes:
        answer = input(f'Delete "{task.title}"? [y/N] ').strip().lower()
        if answer != "y":
            print("Aborted.")
            return 0
    storage.remove(task.id)
    print(f"Removed: {task.title}")
    return 0


def cmd_list(args, storage, config) -> int:
    tasks = storage.list_incomplete()
    if not tasks:
        print("No tasks.")
        write_last_shown(storage.home, [])
        return 0
    for i, task in enumerate(tasks, start=1):
        print(format_task_line(i, task))
    write_last_shown(storage.home, [t.id for t in tasks])
    return 0


def cmd_show(args, storage, config) -> int:
    task = resolve_ref(storage, args.ref)
    if task is None:
        print(f"No such task: {args.ref}")
        return 1
    print(f"[{task.id}] {task.title}")
    if task.project:
        print(f"project: {task.project}")
    if task.due:
        print(f"due: {task.due}")
    print(f"created: {task.created_at}")
    if task.notes:
        print("notes:")
        for line in task.notes.splitlines():
            print(f"  {line}")
    return 0


def _register_done_rm_list(sub):
    p_done = sub.add_parser("done", help="Mark a task complete (archives it).")
    p_done.add_argument("ref", help="Position (from last list) or task id.")
    p_done.set_defaults(func=cmd_done)

    p_rm = sub.add_parser("rm", help="Delete an irrelevant task (no archive).")
    p_rm.add_argument("ref", help="Position (from last list) or task id.")
    p_rm.add_argument("-y", "--yes", action="store_true", help="Skip confirmation.")
    p_rm.set_defaults(func=cmd_rm)

    p_list = sub.add_parser("list", help="Show all incomplete tasks.")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Show one task in full, including notes.")
    p_show.add_argument("ref", help="Position (from last list) or task id.")
    p_show.set_defaults(func=cmd_show)


_SUBCOMMANDS.append(_register_done_rm_list)


def cmd_undone(args, storage, config) -> int:
    restored = storage.uncomplete(args.ref)
    if restored is None:
        print("Nothing to restore." if args.ref is None
              else f"No such completed task: {args.ref}")
        return 1
    print(f"Restored: {restored.title} (bottom of the list — reprioritize as needed)")
    return 0


def _register_undone(sub):
    p = sub.add_parser("undone", help="Restore a mistakenly-completed task.")
    p.add_argument("ref", nargs="?", default=None,
                   help="Task id (default: most recently completed).")
    p.set_defaults(func=cmd_undone)


_SUBCOMMANDS.append(_register_undone)


def open_in_editor(initial: str, config: Config, editor_fn=None) -> str | None:
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(initial)
        path = f.name
    try:
        if editor_fn is not None:
            rc = editor_fn(path) or 0
        else:
            editor = config.editor or os.environ.get("EDITOR") or "vi"
            # shlex.split so multi-word editors ("code -w") don't exec a
            # binary literally named "code -w".
            rc = subprocess.call([*shlex.split(editor), path])
        if rc != 0:
            return None  # editor aborted (e.g. vim :cq) — apply nothing
        with open(path) as fh:
            return fh.read()
    finally:
        os.unlink(path)


def task_to_edit_buffer(task: Task) -> str:
    buf = (f"title: {task.title}\n"
           f"project: {task.project or ''}\n"
           f"due: {task.due or ''}\n"
           "notes:\n")
    if task.notes:
        buf += task.notes.rstrip("\n") + "\n"
    return buf


def apply_edit_buffer(task: Task, text: str) -> dict:
    changes: dict = {}
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip().lower().startswith("notes:"):
            # Consume-rest: everything below belongs to notes, verbatim.
            first = line.partition(":")[2].strip()
            body_lines = ([first] if first else []) + lines[i + 1:]
            body = "\n".join(body_lines).strip()
            changes["notes"] = body or None
            break
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if key in {"title", "project", "due"}:
            changes[key] = value or None
    return changes


def cmd_edit(args, storage, config, editor_fn=None) -> int:
    task = resolve_ref(storage, args.ref)
    if task is None:
        print(f"No such task: {args.ref}")
        return 1
    text = open_in_editor(task_to_edit_buffer(task), config, editor_fn=editor_fn)
    if text is None:
        print("Editor exited with an error — no changes applied.")
        return 1
    changes = apply_edit_buffer(task, text)
    if changes.get("due"):
        normalized = parse_date(changes["due"])
        if normalized is None:
            print(f"Invalid date: {changes['due']!r} — no changes applied.")
            return 1
        changes["due"] = normalized
    updated = storage.update(task.id, **changes)
    print(f"Updated: {updated.title}")
    return 0


def cmd_clear_done(args, storage, config) -> int:
    pending = len(storage._read(storage.done_path))
    if pending and not args.yes:
        answer = input(f"Clear {pending} completed task(s)? [y/N] ").strip().lower()
        if answer != "y":
            print("Aborted.")
            return 0
    count = storage.clear_done()
    print(f"Cleared {count} completed task(s).")
    return 0


def _register_edit_cleardone(sub):
    p_edit = sub.add_parser("edit", help="Edit a task in $EDITOR.")
    p_edit.add_argument("ref", help="Position (from last list) or task id.")
    p_edit.set_defaults(func=cmd_edit)

    p_clear = sub.add_parser("clear-done", help="Delete completed-task history.")
    p_clear.add_argument("-y", "--yes", action="store_true", help="Skip confirmation.")
    p_clear.set_defaults(func=cmd_clear_done)


_SUBCOMMANDS.append(_register_edit_cleardone)


_PRIORITY_HEADER = (
    "# Reorder tasks: top line = highest priority. Save to apply.\n"
    "# Delete a line to DELETE that task. Lines starting with # are ignored.\n"
    "# Emptying the buffer or exiting non-zero (e.g. :cq) aborts with no changes.\n"
)


def build_priority_buffer(tasks: list[Task]) -> str:
    lines = [_PRIORITY_HEADER.rstrip("\n")]
    for t in tasks:
        parts = [f"{t.id}  {t.title}"]
        if t.project:
            parts.append(f"#{t.project}")
        if t.due:
            parts.append(f"due {t.due}")
        lines.append("  ".join(parts))
    return "\n".join(lines) + "\n"


def parse_priority_buffer(text: str) -> list[str]:
    ids: list[str] = []
    seen: set[str] = set()
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        token = stripped.split()[0]
        if token not in seen:
            seen.add(token)
            ids.append(token)
    return ids


def cmd_prioritize(args, storage, config, editor_fn=None) -> int:
    before = storage.list_incomplete()
    if not before:
        print("No tasks.")
        return 0
    text = open_in_editor(build_priority_buffer(before), config, editor_fn=editor_fn)
    if text is None:
        print("Editor exited with an error — no changes applied.")
        return 1
    new_ids = parse_priority_buffer(text)
    if not new_ids:
        print("Empty buffer — no changes applied. "
              "(Delete individual lines to delete tasks.)")
        return 1
    known = {t.id for t in before}
    unknown = [i for i in new_ids if i not in known]
    if unknown:
        print(f"Unrecognized id(s): {', '.join(unknown)} — no changes applied.")
        return 1
    storage.reorder(new_ids)
    deleted = len(before) - len(new_ids)
    print(f"Reordered {len(new_ids)} task(s); deleted {deleted}.")
    return 0


def _register_prioritize(sub):
    p = sub.add_parser("prioritize", aliases=["pri"],
                       help="Reorder tasks by priority in $EDITOR.")
    p.set_defaults(func=cmd_prioritize)


_SUBCOMMANDS.append(_register_prioritize)


if __name__ == "__main__":
    raise SystemExit(main())
