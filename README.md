# todo — a fast personal task tracker

A single-file, zero-dependency Python CLI for capturing tasks, prioritizing
them with an editor-reorder flow, and showing your top N (default 3).

## Requirements

- Python **3.11+** (uses `tomllib`). No third-party packages.

## Install

```bash
# Put todo.py somewhere permanent, then symlink onto your PATH:
ln -s "$PWD/todo.py" /usr/local/bin/todo
chmod +x todo.py    # optional; or invoke as `python3 todo.py`
```

## Usage

```bash
todo add "Review PR #482"              # capture — the text is the title, verbatim
todo add "Ship deploy" --due jul10 --project work
todo                                   # show top 3
todo top 5                             # show top 5
todo prioritize                        # reorder in $EDITOR (top = highest)
todo done 1                            # complete by position (or by id)
todo undone                            # oops — restore the last completed task
todo rm 2                              # delete an irrelevant task
todo list                             # all incomplete
todo show 1                            # one task in full, including notes
todo edit 1                            # edit a task in $EDITOR
todo clear-done                        # wipe completed history
```

### Titles & dates

- The capture text is the title, **verbatim** — `#` and `@` have no special
  meaning, so "Review PR #482" is stored exactly as typed.
- `--due` (and the `due:` line in the edit buffer) accepts `2026-07-10`,
  `jul10`, `today`, `tomorrow`, normalized to ISO. An unparseable date is a
  hard error — nothing is stored or changed.

### Notes

Attach free-form context to a task — doc links, Slack threads, DRI/TL
aliases — via `todo edit <ref>`: everything under the `notes:` line in the
buffer is saved verbatim (plain text, nothing to escape). Tasks with notes
show a `+notes` marker in lists; `todo show <ref>` prints the full block.

## Data & portability

- All data lives in `~/.todo/` (`tasks.json`, `done.json`, `config.toml`),
  overridable via `$TODO_HOME`.
- Data files are machine-owned: writes are atomic, and a malformed file
  produces a clean one-line error (never a traceback). They're plain text
  and diffable, but the supported editing surfaces are `todo edit` and
  `todo prioritize` — hand-edit at your own risk.
- **Move to another machine:** copy `todo.py` and (optionally) the `~/.todo/`
  directory. Nothing to install.
- `config.toml`:
  ```toml
  top_n = 3
  # editor = "code -w"
  ```

## Alfred workflow

See `alfred/README.md` (Task 13) to import the workflow for `todo <text>` capture
and a `top` list you can act on.

## Development

```bash
pip install -r requirements-dev.txt
python3 -m pytest -v
```
