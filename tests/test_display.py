import json
import todo


def seed(tmp_path, titles):
    s = todo.Storage(tmp_path)
    for t in titles:
        s.add(todo.Task(id="", title=t))
    return s


def test_top_prints_default_three(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    seed(tmp_path, ["a", "b", "c", "d"])
    todo.main(["top"])
    out = capsys.readouterr().out
    assert "1. a" in out and "3. c" in out and "d" not in out


def test_bare_todo_shows_top(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    seed(tmp_path, ["a", "b"])
    todo.main([])
    assert "1. a" in capsys.readouterr().out


def test_top_records_last_shown(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = seed(tmp_path, ["a", "b"])
    todo.main(["top"])
    ids = json.loads((tmp_path / ".last_shown.json").read_text())
    assert ids == [t.id for t in s.list_incomplete()]


def test_top_line_includes_metadata(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    todo.Storage(tmp_path).add(todo.Task(id="", title="Ship", project="work", due="2026-07-10"))
    todo.main(["top"])
    out = capsys.readouterr().out
    assert "#work" in out and "2026-07-10" in out


def test_top_empty(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    todo.main(["top"])
    assert "No tasks." in capsys.readouterr().out


def test_top_marks_tasks_with_notes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    todo.Storage(tmp_path).add(
        todo.Task(id="", title="Ship", notes="https://docs/runbook"))
    todo.main(["top"])
    out = capsys.readouterr().out
    assert "+notes" in out
    assert "runbook" not in out          # marker only, never the content


def test_corrupt_tasks_json_fails_cleanly(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    (tmp_path / "tasks.json").write_text("[oops")
    assert todo.main(["top"]) == 1
    out = capsys.readouterr().out
    assert "tasks.json" in out and "Traceback" not in out
