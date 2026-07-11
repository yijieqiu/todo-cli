import tomllib  # noqa: F401  (asserts we're on 3.11+)
import todo


def test_todo_home_uses_env(tmp_path, monkeypatch):
    target = tmp_path / "custom-todo"
    monkeypatch.setenv("TODO_HOME", str(target))
    home = todo.todo_home()
    assert home == target
    assert home.is_dir()


def test_load_config_defaults_when_missing(tmp_path):
    cfg = todo.load_config(tmp_path)
    assert cfg.top_n == 3
    assert cfg.editor is None


def test_load_config_reads_toml(tmp_path):
    (tmp_path / "config.toml").write_text('top_n = 5\neditor = "nano"\n')
    cfg = todo.load_config(tmp_path)
    assert cfg.top_n == 5
    assert cfg.editor == "nano"


def test_task_roundtrips_through_dict():
    t = todo.Task(id="a1b2c3", title="Ship it", project="work",
                  due="2026-07-10", notes="runbook: https://docs/x\nDRI: @jsmith",
                  created_at="2026-07-07T09:00:00")
    assert todo.Task.from_dict(t.to_dict()) == t


def test_load_config_bad_toml_warns_and_defaults(tmp_path, capsys):
    (tmp_path / "config.toml").write_text("top_n = = 5\n")
    cfg = todo.load_config(tmp_path)
    assert cfg.top_n == 3
    assert "config.toml" in capsys.readouterr().err


def test_now_iso_has_seconds_precision():
    s = todo.now_iso()
    # e.g. 2026-07-07T09:15:00 — 19 chars, no microseconds
    assert len(s) == 19 and s[10] == "T"
