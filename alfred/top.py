#!/usr/bin/env python3
"""Emit the top N incomplete tasks as Alfred Script Filter JSON."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import todo  # noqa: E402

home = todo.todo_home()
config = todo.load_config(home)
tasks = todo.Storage(home).list_incomplete()[: config.top_n]

items = [{
    "uid": t.id,
    "title": t.title,
    "subtitle": " ".join(filter(None, [
        f"#{t.project}" if t.project else "",
        f"due {t.due}" if t.due else "",
    ])) or "no metadata",
    "arg": t.id,  # passed to a Run Script action: todo done "$1"
} for t in tasks]

print(json.dumps({"items": items or [{"title": "No tasks", "subtitle": "", "valid": False}]}))
