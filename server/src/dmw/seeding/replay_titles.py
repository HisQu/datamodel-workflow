"""A replayed change set's title: the recorded title with the recorded change set's ID, by
which a second load finds the replay and a library pin names the state it made."""

from __future__ import annotations

import re
from typing import Final

_REPLAY_SUFFIX: Final = re.compile(r" \(saved run (?P<recorded>[0-9a-f-]{36})\)$")


def replay_title(title: str, recorded_change_set_id: str) -> str:
    """The title of its replay. A change set that was itself a replay (recorded on a seeded
    server) keeps its title, so the saved run it came from finds it too."""
    if _REPLAY_SUFFIX.search(title) is not None:
        return title
    return f"{title} (saved run {recorded_change_set_id})"


def replayed_change_set_id(title: str) -> str | None:
    """The recorded change set a replay's title names; `None` if it names none."""
    match = _REPLAY_SUFFIX.search(title)
    return match["recorded"] if match is not None else None
