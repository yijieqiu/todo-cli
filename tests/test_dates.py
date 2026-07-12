from datetime import date
import todo


TODAY = date(2026, 7, 7)


def test_iso_passthrough():
    assert todo.parse_date("2026-07-10", TODAY) == "2026-07-10"


def test_today_and_tomorrow():
    assert todo.parse_date("today", TODAY) == "2026-07-07"
    assert todo.parse_date("Tomorrow", TODAY) == "2026-07-08"


def test_month_abbrev_day_same_year():
    assert todo.parse_date("jul10", TODAY) == "2026-07-10"


def test_month_abbrev_day_rolls_to_next_year():
    # Jan 5 already passed in July -> next year
    assert todo.parse_date("jan5", TODAY) == "2027-01-05"


def test_non_dates_return_none():
    assert todo.parse_date("john", TODAY) is None
    assert todo.parse_date("lunch", TODAY) is None
    assert todo.parse_date("2026-13-40", TODAY) is None
