import todo


def test_main_with_no_args_returns_zero(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    assert todo.main([]) == 0


def test_build_parser_exposes_subparsers(tmp_path, monkeypatch):
    monkeypatch.setenv("TODO_HOME", str(tmp_path))
    parser = todo.build_parser()
    # Adding subcommands in later tasks must not break construction.
    assert parser is not None
