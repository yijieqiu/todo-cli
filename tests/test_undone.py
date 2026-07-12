import json
import todo


def seed_completed(tmp_path, titles):
    s = todo.Storage(tmp_path)
    tasks = [s.add(todo.Task(id="", title=t)) for t in titles]
    for t in tasks:
        s.complete(t.id)
    return s, tasks


def test_uncomplete_restores_most_recent_to_bottom(tmp_path):
    s, tasks = seed_completed(tmp_path, ["a", "b"])
    s.add(todo.Task(id="", title="c"))
    restored = s.uncomplete()
    assert restored.id == tasks[1].id            # most recent completion
    assert restored.completed_at is None
    assert [t.title for t in s.list_incomplete()] == ["c", "b"]   # bottom
    assert [d["title"] for d in json.loads(s.done_path.read_text())] == ["a"]


def test_uncomplete_by_id(tmp_path):
    s, tasks = seed_completed(tmp_path, ["a", "b"])
    restored = s.uncomplete(tasks[0].id)
    assert restored.title == "a"
    assert [t.title for t in s.list_incomplete()] == ["a"]


def test_uncomplete_empty_or_unknown_returns_none(tmp_path):
    s = todo.Storage(tmp_path)
    assert s.uncomplete() is None
    assert s.uncomplete("zzzzzz") is None


def test_cmd_undone_no_arg(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    seed_completed(tmp_path, ["a"])
    assert todo.main(["undone"]) == 0
    assert "Restored: a" in capsys.readouterr().out


def test_cmd_undone_empty_history_errors(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    assert todo.main(["undone"]) == 1
    assert "Nothing to restore" in capsys.readouterr().out
