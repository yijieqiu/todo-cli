import todo


def test_build_buffer_has_ids_and_header():
    tasks = [todo.Task(id="aaa111", title="Ship", project="work", due="2026-07-10"),
             todo.Task(id="bbb222", title="Call dentist")]
    buf = todo.build_priority_buffer(tasks)
    assert buf.splitlines()[0].startswith("#")   # header comment
    assert "aaa111  Ship" in buf and "#work" in buf
    assert "bbb222  Call dentist" in buf


def test_parse_buffer_returns_ids_in_order_skipping_comments():
    text = ("# header\n"
            "bbb222  Call dentist\n"
            "aaa111  Ship  #work  due 2026-07-10\n"
            "\n")
    assert todo.parse_priority_buffer(text) == ["bbb222", "aaa111"]


def test_cmd_prioritize_reorders(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    a = s.add(todo.Task(id="", title="a"))
    b = s.add(todo.Task(id="", title="b"))

    def fake_editor(path):
        with open(path, "w") as f:
            f.write(f"{b.id}  b\n{a.id}  a\n")

    args = type("A", (), {})()
    todo.cmd_prioritize(args, s, todo.Config(), editor_fn=fake_editor)
    assert [t.title for t in s.list_incomplete()] == ["b", "a"]


def test_cmd_prioritize_deletes_removed_lines(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    a = s.add(todo.Task(id="", title="a"))
    s.add(todo.Task(id="", title="b"))

    def fake_editor(path):
        with open(path, "w") as f:
            f.write(f"{a.id}  a\n")   # b's line removed

    args = type("A", (), {})()
    todo.cmd_prioritize(args, s, todo.Config(), editor_fn=fake_editor)
    assert [t.title for t in s.list_incomplete()] == ["a"]
    assert "deleted 1" in capsys.readouterr().out


def test_parse_buffer_dedupes_repeated_ids():
    text = "aaa111  Ship\naaa111  Ship (accidental paste)\nbbb222  Call\n"
    assert todo.parse_priority_buffer(text) == ["aaa111", "bbb222"]


def test_cmd_prioritize_aborts_on_empty_buffer(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    s.add(todo.Task(id="", title="a"))

    def fake_editor(path):
        with open(path, "w") as f:
            f.write("# only comments left\n")

    args = type("A", (), {})()
    assert todo.cmd_prioritize(args, s, todo.Config(), editor_fn=fake_editor) == 1
    assert [t.title for t in s.list_incomplete()] == ["a"]   # untouched
    assert "no changes" in capsys.readouterr().out.lower()


def test_cmd_prioritize_aborts_on_unknown_id(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    a = s.add(todo.Task(id="", title="a"))
    s.add(todo.Task(id="", title="b"))

    def fake_editor(path):
        with open(path, "w") as f:
            # b's id mangled by a stray keystroke — must not delete b.
            f.write(f"{a.id}  a\nzzzzzz  b\n")

    args = type("A", (), {})()
    assert todo.cmd_prioritize(args, s, todo.Config(), editor_fn=fake_editor) == 1
    assert len(s.list_incomplete()) == 2                     # untouched


def test_cmd_prioritize_aborts_on_editor_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    s = todo.Storage(tmp_path)
    s.add(todo.Task(id="", title="a"))
    s.add(todo.Task(id="", title="b"))

    args = type("A", (), {})()
    rc = todo.cmd_prioritize(args, s, todo.Config(), editor_fn=lambda path: 1)
    assert rc == 1
    assert len(s.list_incomplete()) == 2                     # untouched
