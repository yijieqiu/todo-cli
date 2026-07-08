# Design: `todo` — a fast personal task tracker

**Date:** 2026-07-07
**Status:** Approved design, pending implementation plan

## Purpose

A lightweight, portable CLI for capturing tasks quickly, prioritizing them ad-hoc,
and surfacing the top N highest-priority tasks (default N=3). Optimized for speed of
capture, text-based (reviewable, diffable) storage, and frictionless duplication to a second machine
(e.g. work). Functionality is prioritized over UI; the tool is expected to evolve
through experimentation, so the initial version stays deliberately small.

## Non-goals (v1, YAGNI)

Recurring tasks, subtasks, multiple tags per task, numeric priority scores,
multi-list or cross-machine data sync, reminders/notifications, an ambient
menu-bar/always-on display, a trash bin / undo for *deletions* (reversing a mistaken
*completion* is in scope via `undone`), and archiving beyond a simple bulk clear. All remain reachable later thanks to the storage interface and
stable task IDs.

## Guiding decisions (with rationale)

- **Storage: JSON behind a thin interface, machine-owned.** Chosen for prototyping
  simplicity: text-based (reviewable, git-diffable, trivially portable), with a clean
  upgrade path to SQLite or another format if real relational needs ever appear. The
  raw files are **not an editing surface**: enriching a task with context (links,
  DRIs, docs) goes through the `edit` flow's `notes` section, and the tool guards
  itself — a malformed file produces a clean one-line error (never a traceback) and
  writes are atomic (temp file + rename). Hand-edits remain possible but unsupported.
- **Runtime: Python 3 (stdlib only).** Preinstalled on macOS and Linux, fast cold start,
  zero-dependency single-file distribution. Chosen as a *reversible prototype* decision —
  the flow/UX can migrate to another language later, made easier by the storage interface.
- **Prioritization: editor reorder (rebase-style).** Reuses existing editor skills, needs
  no custom TUI, and aligns with text-file ergonomics.
- **Capture: verbatim title, flags-only metadata.** (Revised from an earlier hybrid
  shorthand+flags design during plan review.) The capture text is the title, exactly as
  typed — no `#`/`@` interpretation, no escape rules. Inline shorthand made real titles
  ambiguous ("Review PR #482" silently became project `482`) and needed safety rules to
  patch around; predictable capture beats saving a few keystrokes. Metadata comes from
  `--project`/`--due`, or is attached later via `edit` — the same capture-fast,
  enrich-later pattern as notes.

## Architecture

Single-file Python CLI (`todo.py`, zero third-party deps), layered so each unit has one
responsibility and can be tested in isolation.

```
Alfred workflow ─┐
                 ├─►  CLI (argparse)  ──►  core logic  ──►  Storage interface  ──►  tasks.json
Terminal ────────┘     (parse args,      (four flows, date   (JSON impl today,       done.json
                        format output)    parse/validation)   SQLite tomorrow)
```

- **CLI layer** — argument parsing and output formatting. Thin.
- **Core logic** — the four flows (capture, prioritize, display, complete) plus the
  capture builder and date parser. Pure functions where practical.
- **Storage interface** — a `Storage` class with:
  `add()`, `list_incomplete()`, `list_all()`, `get()`, `get_active()`, `reorder()`,
  `complete()`, `uncomplete()`, `remove()`, `update()`, `clear_done()`. JSON
  implementation today; a future SQLite
  backend changes only this file and must pass the same test suite.

## Data model

Each task is an object; in `tasks.json` the **array order is the priority** (index 0 =
highest).

```json
{
  "id": "a1b2c3",                    // stable 6-char slug, immutable, never all-digits
  "title": "Ship deploy script",
  "project": "work",                 // nullable
  "due": "2026-07-10",               // nullable, ISO date (YYYY-MM-DD)
  "notes": null,                     // nullable, free-form multi-line context
                                     // (doc links, Slack threads, DRI/TL aliases)
  "created_at": "2026-07-07T09:15:00",
  "completed_at": null               // set when moved to done.json
}
```

### Files (under `~/.todo/`, overridable via `$TODO_HOME`)

- `tasks.json` — active (incomplete) tasks only; array order = priority.
- `done.json` — completed tasks, append-only; each has `completed_at` set.
- `config.toml` — `top_n = 3`, optional `editor` (may be multi-word, e.g. `"code -w"`),
  optional `date_format`.

Splitting active from completed keeps the working list short and hand-editable, and makes
"bulk clear completed" a truncation of one file.

**Atomicity of file moves:** any operation that moves a task between files writes the
**destination first, then the source**, so a crash between writes yields a harmless
duplicate (recoverable) rather than a lost task. `done` appends to `done.json` before
removing from `tasks.json`; `undone` appends to `tasks.json` before removing from
`done.json`.

## The four flows

### Capture — `todo add "<text>" [--due <date>] [--project <name>]`

The text is the title, **verbatim** — no inline parsing, no escape rules. Titles like
"Review PR #482" or "Ping @john" are stored exactly as typed (leading/trailing
whitespace trimmed, inner spacing preserved). Metadata is flags-only:

- `--project <name>` sets the project.
- `--due <date>` accepts ISO (`2026-07-10`), short (`jul10`), and a few natural words
  (`today`, `tomorrow`) via a small hand-rolled stdlib parser, normalized to ISO on
  storage. An unparseable date is a **hard error** (exit 1, nothing stored) — garbage
  must never land in the `due` field.

New tasks append to the **bottom** (lowest priority) until the next prioritize.

Through Alfred the whole query arrives as one quoted argument and becomes the title;
project/due/notes are attached afterwards via `todo edit`.

### Prioritize — `todo prioritize`

Opens all incomplete tasks in `$EDITOR` as a rebase-style buffer, one task per line,
each prefixed with its stable ID. The user rearranges lines (top = highest), saves, quits.

- Reorder persists by matching IDs, not line text.
- **Deleting a line deletes that task** (bulk equivalent of `rm`); a summary of applied
  changes (reordered / deleted) prints after save.
- **Abort semantics (git-rebase parity):** no changes are applied if the editor exits
  non-zero (e.g. vim `:cq`), the saved buffer is empty, or any line's id is
  unrecognized — a typo'd id must never silently delete the real task. Duplicate
  lines dedupe (first occurrence wins) so a copy-paste cannot duplicate a task.

### Display — `todo` (bare) or `todo top [N]`

Prints the first N incomplete tasks in priority order (default from config, N=3). Because
the display is always "first N incomplete tasks," completing #1 automatically reveals what
was #4 — no special state to track. The most recently shown list is cached so positional
references resolve correctly. Tasks with notes carry a `+notes` marker in list lines
(the one-liners stay scannable); full content prints via `todo show <ref>`.

### Complete — `todo done <pos|id>`

Marks a task accomplished: sets `completed_at` and moves it from `tasks.json` to
`done.json`. `<pos>` resolves against the last-shown list; `<id>` is the stable slug.

References for `done`/`rm`/`edit` resolve against **active** tasks only — `done.json` is
an archive, not an editing surface. Acting on an already-completed task reports
"No such task"; a mistaken completion is reversed with `todo undone` (below).

## Supporting commands

- `todo list` — all incomplete tasks (not just top N).
- `todo rm <pos|id>` — discard a task that is **no longer relevant**. Hard-deletes from
  `tasks.json` after a confirmation prompt (`Delete "…"? [y/N]`). Does **not** archive to
  `done.json` — it was never done. This is the single-task equivalent of deleting a line
  in the prioritize buffer.
- `todo undone [id]` — restore a mistakenly-completed task: clears `completed_at` and
  moves it from `done.json` back to the **bottom** of `tasks.json` (it re-enters the
  unprioritized pool, like a fresh capture). With no argument, restores the most
  recently completed task. Positions never apply — the done list is never displayed
  as a numbered list.
- `todo show <pos|id>` — print one task in full: title, id, project, due, created, and
  the complete notes block. The read-only companion to `edit`.
- `todo edit <pos|id>` — open a single task in `$EDITOR` to change title/metadata.
  The buffer ends with a consume-rest `notes:` section: everything below that line is
  saved verbatim as free-form multi-line notes (links, DRI aliases, etc.) — no quoting
  or escaping, since the buffer is plain text, not JSON. The `due:` line accepts the
  same date language as `--due` and is normalized to ISO; an unparseable date aborts
  the whole edit with no changes. Aborts likewise if the editor exits non-zero. Notes
  are attached post-capture by design; `add` stays a fast one-liner.
- `todo clear-done` — truncate `done.json` (bulk-remove completed history), with confirmation.

**`done` vs `rm`** are intentionally distinct: `done` = accomplished (archived);
`rm` = abandoned (deleted, no history).

## Alfred integration (in scope for v1)

An Alfred workflow, committed to the repo as both source and an importable
`.alfredworkflow`, with two Script Filter keywords that shell out to `todo.py`:

- `todo <text>` → runs `todo add "{query}"`; the query becomes the title verbatim
  (metadata is attached later via `todo edit`).
- `top` → lists the top N; pressing Enter on a highlighted item runs `todo done <id>`.

## Config & portability

- Data and config live under `~/.todo/`, overridable via `$TODO_HOME`.
- Setting up a second machine: copy `todo.py` (and optionally import the Alfred workflow),
  ensure Python 3 is present (it is, on macOS/Linux), and symlink `todo` onto `$PATH`.
  No install step, no dependencies.
- Moving the data is copying the `~/.todo/` directory.

## Testing

Pytest against core logic and the storage interface:

- Capture: title stored verbatim (`#482` / `@john` intact); strict `--due` — an
  unparseable date errors and stores nothing.
- Date parser: ISO, short, and natural-word inputs; edit-buffer `due:` normalized to
  ISO, unparseable values abort the edit.
- Reorder-by-ID correctness; line-deletion → task-deletion.
- Prioritize aborts leave tasks untouched: non-zero editor exit, empty buffer,
  unknown id; duplicate lines dedupe.
- Top-N reveal behavior after completion.
- `done` moves active→done with correct write ordering; `rm` hard-deletes without archiving;
  `clear-done` truncates.
- `undone` restores destination-first (append to active, then remove from done), clears
  `completed_at`, lands at the bottom; no-arg restores the most recent completion.
- Reference resolution ignores completed tasks; ids are never all-digits, so id and
  positional refs cannot collide.
- Notes: edit-buffer consume-rest roundtrip (multi-line, colon-containing lines stay
  verbatim), `+notes` marker in list lines, `show` output.
- Robustness: a malformed `tasks.json`/`config.toml` yields a clean one-line error or
  warning (no traceback); writes leave no temp files behind.
- The `Storage` interface has its own suite so a future SQLite backend can be verified
  against the same tests.

## Future directions (enabled, not built)

SQLite backend, projects/tags as first-class relations, recurring tasks, subtasks,
soft-delete/undo, an ambient display surface, and a `todo archive` sweep. The storage
interface and stable IDs are the seams that make these additive rather than rewrites.
