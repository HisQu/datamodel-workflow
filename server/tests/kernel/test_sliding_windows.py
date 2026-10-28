"""Sliding-window counts keep a bounded number of keys (security review L-10)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from dmw.kernel.sliding_windows import SlidingWindows

_START = datetime(2026, 1, 1, tzinfo=UTC)


def test_an_event_counts_until_it_is_a_full_window_old() -> None:
    windows = SlidingWindows(timedelta(minutes=1))
    windows.count("fictional", _START)

    assert windows.recent("fictional", _START + timedelta(seconds=59)) == 1
    assert windows.recent("fictional", _START + timedelta(minutes=1)) == 0


def test_beyond_the_bound_the_least_recently_counted_keys_go() -> None:
    windows = SlidingWindows(timedelta(minutes=1), maximum_keys=3)
    windows.count("first", _START)
    windows.count("second", _START)
    windows.count("first", _START)
    for key in ("third", "fourth"):
        windows.count(key, _START)

    assert windows.recent("second", _START) == 0, "the least recently counted key went"
    assert windows.recent("first", _START) == 2
    assert windows.recent("fourth", _START) == 1
