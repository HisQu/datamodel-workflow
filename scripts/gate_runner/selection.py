"""What a selection of server tests holds, by path alone (plan.py): whether a named test may lie
in an area, how many of the tip's test modules a selection holds, and which shard holds a path."""

from __future__ import annotations

import posixpath
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


def reaches(test: str, area: str) -> bool:
    """Whether a named test (a path under server/, `path::name` too) may lie in `area` or hold it,
    its path normalized first; so does one leaving server/ or absolute, which this can't place."""
    path = posixpath.normpath(test.split("::", 1)[0].replace("\\", "/"))
    if path in {".", ".."} or path.startswith(("/", "../")) or ":" in path:
        return True
    return path == area or path.startswith(f"{area}/") or area.startswith(f"{path}/")


def held_modules(selection: Sequence[str], server_tests: frozenset[str]) -> int:
    """How many of the tip's test modules a selection of paths under server/ holds."""
    return sum(
        is_test_module(test) and any(reaches(test, path) for path in selection)
        for test in server_tests
    )


def is_test_module(path: str) -> bool:  # a data file named test_* empties a pytest run
    return PurePosixPath(path).match("test_*.py")


def shard_holding(test: str, shards: Mapping[str, Sequence[str]]) -> str:
    """The shard whose most specific path holds a selected path; `rest` for one that none holds."""
    holding = [(len(p), name) for name, paths in shards.items() for p in paths if lies_in(test, p)]
    return max(holding)[1] if holding else "rest"


def nested(
    shard: str, selection: Sequence[str], shards: Mapping[str, Sequence[str]]
) -> tuple[str, ...]:
    """The other shards' paths inside `shard`'s selection, which those shards run instead."""
    return tuple(
        inner
        for name, paths in shards.items()
        if name != shard
        for inner in paths
        if any(lies_in(inner, outer) for outer in selection)
    )


def lies_in(test: str, path: str) -> bool:
    return test == path or test.startswith(f"{path}/")
