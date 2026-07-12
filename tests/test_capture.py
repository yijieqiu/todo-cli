from datetime import date

import pytest
import todo

TODAY = date(2026, 7, 7)


def parse(text, **kw):
    return todo.parse_capture(text, today=TODAY, **kw)


def test_title_is_verbatim():
    t = parse("Review PR #482 and ping @john about lunch")
    assert t.title == "Review PR #482 and ping @john about lunch"
    assert t.project is None and t.due is None


def test_title_is_stripped_but_inner_spacing_kept():
    assert parse("  Fix the  spacing bug  ").title == "Fix the  spacing bug"


def test_flags_set_metadata():
    t = parse("Ship it", due_flag="jul10", project_flag="work")
    assert t.project == "work"
    assert t.due == "2026-07-10"          # normalized to ISO


def test_due_flag_accepts_natural_words():
    assert parse("x", due_flag="tomorrow").due == "2026-07-08"


def test_unparseable_due_raises():
    with pytest.raises(ValueError) as exc:
        parse("Ship it", due_flag="asap")
    assert "asap" in str(exc.value)
