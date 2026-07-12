# Alfred workflow for `todo`

Two keywords that shell out to the `todo` CLI (must be on your `$PATH`).

## Build it (one-time, in Alfred 5)

1. Alfred Preferences → **Workflows** → **+** → **Blank Workflow**. Name it "todo".
2. **Capture** — add a **Keyword** input (keyword: `todo`, "Argument Required")
   → connect to a **Run Script** action (`/bin/bash`):
   ```bash
   todo add "{query}"
   ```
3. **Top list** — add a **Script Filter** input (keyword: `top`, "Argument Optional"),
   Language `/usr/bin/python3`, script:
   ```bash
   python3 "/ABSOLUTE/PATH/TO/alfred/top.py"
   ```
   Connect it to a **Run Script** action (`/bin/bash`) that completes on Enter:
   ```bash
   todo done "{query}"
   ```
4. Right-click the workflow → **Export…** → save `todo.alfredworkflow` into this
   `alfred/` folder so it's versioned.

## Notes

- Alfred passes `{query}` as one quoted argument; it becomes the task title
  verbatim. Attach project/due/notes afterwards with `todo edit`.
- `top.py` imports `todo.py` from the repo root; keep them in the same checkout,
  or adjust `sys.path`.
