from datetime import date

from scripts.generate_stats import _format_streak_range, _render_streak_svg, compute_streaks


def test_compute_streaks_active_today() -> None:
    days = {
        "2026-11-19": 0,
        "2026-11-20": 5,
        "2026-11-21": 2,
        "2026-11-22": 1,
    }
    res = compute_streaks(days, today=date(2026, 11, 22))
    assert res == {
        "current_length": 3,
        "current_start": "2026-11-20",
        "current_end": "2026-11-22",
        "longest_length": 3,
        "longest_start": "2026-11-20",
        "longest_end": "2026-11-22",
    }


def test_compute_streaks_bridges_yesterday_when_today_is_zero() -> None:
    days = {
        "2026-11-20": 4,
        "2026-11-21": 3,
        "2026-11-22": 0,
    }
    res = compute_streaks(days, today=date(2026, 11, 22))
    assert res["current_length"] == 2
    assert res["current_start"] == "2026-11-20"
    assert res["current_end"] == "2026-11-21"
    assert res["longest_length"] == 2


def test_compute_streaks_resets_when_yesterday_also_zero() -> None:
    days = {
        "2026-11-18": 2,
        "2026-11-19": 1,
        "2026-11-20": 0,
        "2026-11-21": 0,
    }
    res = compute_streaks(days, today=date(2026, 11, 21))
    assert res["current_length"] == 0
    assert res["current_start"] is None
    assert res["longest_length"] == 2
    assert res["longest_start"] == "2026-11-18"
    assert res["longest_end"] == "2026-11-19"


def test_format_streak_range_cross_year_and_single_day() -> None:
    assert _format_streak_range("2025-12-30", "2026-01-02", 2026) == "Dec 30, 2025 - Jan 2, 2026"
    assert _format_streak_range("2026-12-02", "2026-12-02", 2026) == "Dec 2"
    assert _format_streak_range(None, None, 2026) == "No active days"


def test_render_streak_svg_contains_expected_metrics() -> None:
    user = {
        "createdAt": "2021-09-26T00:00:00Z",
        "allTimeCalendarTotal": 3947,
        "calendarDayCounts": {
            "2026-11-20": 10,
            "2026-11-21": 5,
            "2026-11-22": 1,
        },
    }
    svg = _render_streak_svg(user, today=date(2026, 11, 22))
    assert "3,947" in svg
    assert "Sep 26, 2021 - Present" in svg
    assert ">3</text>" in svg
    assert "Nov 20 - Nov 22" in svg
