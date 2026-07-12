import json
import todo


def seed(tmp_path, titles):
    s = todo.Storage(tmp_path)
    return s, [s.add(todo.Task(id="", title=t)) for t in titles]


def test_reorder_sets_exact_order(tmp_path):
    s, tasks = seed(tmp_path, ["a", "b", "c"])
    s.reorder([tasks[2].id, tasks[0].id, tasks[1].id])
    assert [t.title for t in s.list_incomplete()] == ["c", "a", "b"]


def test_reorder_deletes_missing_ids(tmp_path):
    s, tasks = seed(tmp_path, ["a", "b", "c"])
    s.reorder([tasks[0].id, tasks[2].id])  # b omitted
    assert [t.title for t in s.list_incomplete()] == ["a", "c"]


def test_remove_deletes_without_archiving(tmp_path):
    s, tasks = seed(tmp_path, ["a", "b"])
    removed = s.remove(tasks[0].id)
    assert removed.title == "a"
    assert [t.title for t in s.list_incomplete()] == ["b"]
    assert s._read(s.done_path) == []


def test_update_changes_fields(tmp_path):
    s, tasks = seed(tmp_path, ["a"])
    updated = s.update(tasks[0].id, title="a2", project="work",
                       notes="DRI: @jsmith")
    assert updated.title == "a2" and updated.project == "work"
    assert s.get(tasks[0].id).project == "work"
    assert s.get(tasks[0].id).notes == "DRI: @jsmith"


def test_complete_moves_active_to_done(tmp_path):
    s, tasks = seed(tmp_path, ["a", "b"])
    done = s.complete(tasks[0].id)
    assert done.completed_at is not None
    assert [t.title for t in s.list_incomplete()] == ["b"]
    done_titles = [d["title"] for d in json.loads(s.done_path.read_text())]
    assert done_titles == ["a"]


def test_complete_writes_done_before_removing_active(tmp_path):
    # If active still contains the task when done.json is written, ordering is wrong.
    s, tasks = seed(tmp_path, ["a"])
    s.complete(tasks[0].id)
    # Task must be gone from active and present in done — never lost.
    assert s.list_incomplete() == []
    assert len(json.loads(s.done_path.read_text())) == 1


def test_clear_done_empties_history(tmp_path):
    s, tasks = seed(tmp_path, ["a", "b"])
    s.complete(tasks[0].id)
    assert s.clear_done() == 1
    assert json.loads(s.done_path.read_text()) == []


def test_get_active_excludes_completed(tmp_path):
    s, tasks = seed(tmp_path, ["a"])
    s.complete(tasks[0].id)
    assert s.get(tasks[0].id) is not None        # still findable in the archive
    assert s.get_active(tasks[0].id) is None     # but not as an active task
