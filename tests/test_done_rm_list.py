import todo


def seed(tmp_path, titles):
    s = todo.Storage(tmp_path)
    for t in titles:
        s.add(todo.Task(id="", title=t))
    return s


def test_done_by_position(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    seed(tmp_path, ["a", "b"])
    todo.main(["top"])          # populates last-shown
    todo.main(["done", "1"])
    assert [t.title for t in todo.Storage(tmp_path).list_incomplete()] == ["b"]


def test_done_unknown_ref_errors(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    assert todo.main(["done", "zzz"]) == 1
    assert "No such task" in capsys.readouterr().out


def test_rm_with_yes_flag_deletes_without_archiving(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = seed(tmp_path, ["a", "b"])
    todo.main(["top"])
    todo.main(["rm", "1", "--yes"])
    assert [t.title for t in s.list_incomplete()] == ["b"]
    assert s._read(s.done_path) == []   # rm never archives


def test_rm_aborts_on_no(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = seed(tmp_path, ["a"])
    monkeypatch.setattr("builtins.input", lambda _="": "n")
    todo.main(["rm", s.list_incomplete()[0].id])
    assert len(s.list_incomplete()) == 1  # untouched


def test_list_shows_all(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    seed(tmp_path, ["a", "b", "c", "d"])
    todo.main(["list"])
    out = capsys.readouterr().out
    assert "4. d" in out


def test_done_twice_reports_no_such_task(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    seed(tmp_path, ["a"])
    todo.main(["top"])
    assert todo.main(["done", "1"]) == 0
    capsys.readouterr()
    # Stale position: "1" still points at the archived task — not addressable.
    assert todo.main(["done", "1"]) == 1
    assert "No such task" in capsys.readouterr().out


def test_show_prints_full_detail_including_notes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    t = s.add(todo.Task(id="", title="Ship", project="work",
                        notes="runbook: https://docs/x\nDRI: @jsmith"))
    assert todo.main(["show", t.id]) == 0
    out = capsys.readouterr().out
    assert "Ship" in out and "#work" not in out          # not the list format
    assert "https://docs/x" in out and "@jsmith" in out


def test_show_unknown_ref_errors(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    assert todo.main(["show", "zzz"]) == 1
    assert "No such task" in capsys.readouterr().out
