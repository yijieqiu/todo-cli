import todo


def test_add_stores_verbatim_title(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    todo.main(["add", "Review PR #482 for @john"])
    out = capsys.readouterr().out
    assert out.startswith("Added [")
    task = todo.Storage(tmp_path).list_incomplete()[0]
    assert task.title == "Review PR #482 for @john"
    assert task.project is None and task.due is None


def test_add_with_flags(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    todo.main(["add", "Ship it", "--project", "home", "--due", "2026-08-01"])
    task = todo.Storage(tmp_path).list_incomplete()[0]
    assert task.project == "home" and task.due == "2026-08-01"


def test_add_invalid_due_stores_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    assert todo.main(["add", "Ship it", "--due", "asap"]) == 1
    assert "Invalid date" in capsys.readouterr().out
    assert todo.Storage(tmp_path).list_incomplete() == []


def test_resolve_ref_by_position(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    s.add(todo.Task(id="", title="a"))
    b = s.add(todo.Task(id="", title="b"))
    todo.write_last_shown(tmp_path, [t.id for t in s.list_incomplete()])
    assert todo.resolve_ref(s, "2").id == b.id


def test_resolve_ref_by_id(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    a = s.add(todo.Task(id="", title="a"))
    assert todo.resolve_ref(s, a.id).id == a.id
    assert todo.resolve_ref(s, "999") is None


def test_resolve_ref_ignores_completed_tasks(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    a = s.add(todo.Task(id="", title="a"))
    s.complete(a.id)
    assert todo.resolve_ref(s, a.id) is None   # done.json is archival
