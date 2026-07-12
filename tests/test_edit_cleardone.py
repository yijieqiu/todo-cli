import todo


def test_edit_buffer_roundtrip():
    t = todo.Task(id="x", title="Ship", project="work", due="2026-07-10")
    buf = todo.task_to_edit_buffer(t)
    assert "title: Ship" in buf and "project: work" in buf
    assert buf.rstrip().endswith("notes:")   # empty notes section present
    changes = todo.apply_edit_buffer(t, "title: Ship it\nproject:\ndue: 2026-08-01\n")
    assert changes == {"title": "Ship it", "project": None, "due": "2026-08-01"}


def test_edit_buffer_notes_consume_rest():
    t = todo.Task(id="x", title="Ship", notes="old")
    text = ("title: Ship\n"
            "project:\n"
            "due:\n"
            "notes:\n"
            "runbook: https://docs/x\n"
            "DRI: @jsmith, TL: @mchen\n")
    changes = todo.apply_edit_buffer(t, text)
    # Lines with colons inside notes stay verbatim — never parsed as fields.
    assert changes["notes"] == "runbook: https://docs/x\nDRI: @jsmith, TL: @mchen"
    cleared = todo.apply_edit_buffer(t, "title: Ship\nnotes:\n")
    assert cleared == {"title": "Ship", "notes": None}


def test_cmd_edit_updates_task(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    task = s.add(todo.Task(id="", title="Ship", project="work"))

    def fake_editor(path):
        with open(path, "w") as f:
            f.write("title: Ship it\nproject: home\ndue:\n")

    args = type("A", (), {"ref": task.id})()
    todo.cmd_edit(args, s, todo.Config(), editor_fn=fake_editor)
    updated = s.get(task.id)
    assert updated.title == "Ship it" and updated.project == "home"


def test_cmd_edit_validates_and_normalizes_due(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    task = s.add(todo.Task(id="", title="Ship"))
    args = type("A", (), {"ref": task.id})()

    def sets_short_due(path):
        with open(path, "w") as f:
            f.write("title: Ship\ndue: jul10\nnotes:\n")

    assert todo.cmd_edit(args, s, todo.Config(), editor_fn=sets_short_due) == 0
    assert s.get(task.id).due.endswith("-07-10")   # normalized to ISO

    def sets_garbage_due(path):
        with open(path, "w") as f:
            f.write("title: Changed\ndue: asap\nnotes:\n")

    assert todo.cmd_edit(args, s, todo.Config(), editor_fn=sets_garbage_due) == 1
    assert s.get(task.id).title == "Ship"          # whole edit aborted


def test_cmd_edit_aborts_when_editor_fails(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    task = s.add(todo.Task(id="", title="Ship"))

    args = type("A", (), {"ref": task.id})()
    rc = todo.cmd_edit(args, s, todo.Config(), editor_fn=lambda path: 1)  # vim :cq
    assert rc == 1
    assert s.get(task.id).title == "Ship"   # untouched


def test_clear_done_with_yes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    t = s.add(todo.Task(id="", title="a"))
    s.complete(t.id)
    assert todo.main(["clear-done", "--yes"]) == 0
    assert s._read(s.done_path) == []
