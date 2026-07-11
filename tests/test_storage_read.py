import pytest
import todo


def make_storage(tmp_path):
    return todo.Storage(tmp_path)


def test_add_assigns_id_and_created_at(tmp_path):
    s = make_storage(tmp_path)
    stored = s.add(todo.Task(id="", title="Call dentist"))
    assert len(stored.id) == 6
    assert stored.created_at != ""


def test_add_appends_to_bottom(tmp_path):
    s = make_storage(tmp_path)
    s.add(todo.Task(id="", title="first"))
    s.add(todo.Task(id="", title="second"))
    titles = [t.title for t in s.list_incomplete()]
    assert titles == ["first", "second"]


def test_add_persists_across_instances(tmp_path):
    make_storage(tmp_path).add(todo.Task(id="", title="persisted"))
    assert [t.title for t in make_storage(tmp_path).list_incomplete()] == ["persisted"]


def test_get_finds_by_id(tmp_path):
    s = make_storage(tmp_path)
    stored = s.add(todo.Task(id="", title="findme"))
    assert s.get(stored.id).title == "findme"
    assert s.get("nope") is None


def test_ids_are_unique(tmp_path):
    s = make_storage(tmp_path)
    ids = {s.add(todo.Task(id="", title=f"t{i}")).id for i in range(50)}
    assert len(ids) == 50


def test_ids_are_never_all_digits():
    # An all-digit id (e.g. "123456") would be routed down the positional-ref
    # path by resolve_ref and become unreachable by id (~6% of raw hex ids).
    for _ in range(200):
        assert not todo._new_id(set()).isdigit()


def test_corrupt_json_raises_storage_error(tmp_path):
    (tmp_path / "tasks.json").write_text('[{"id": "a1b2c3",]')
    with pytest.raises(todo.StorageError) as exc:
        make_storage(tmp_path).list_incomplete()
    assert "tasks.json" in str(exc.value)


def test_write_leaves_no_temp_files(tmp_path):
    make_storage(tmp_path).add(todo.Task(id="", title="a"))
    assert [p.name for p in tmp_path.iterdir()] == ["tasks.json"]
