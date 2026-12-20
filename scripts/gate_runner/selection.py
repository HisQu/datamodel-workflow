"""What a selection of server tests holds, by path alone (plan.py): whether a named test may lie
in an area, how many of the tip's test modules a selection holds, which shard holds a path, and
which jobs a focused selection runs in (focused_parts)."""

from __future__ import annotations

import posixpath
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Final

from .shards import SHARDS

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

# The most test modules a builder's focused lane runs as one job; a larger selection runs as the
# merge gate's shards do. Measured in the focused lanes of 15 to 18 Nov 2026 (2 workers, 3 GB
# ask): up to 246 modules a job's own peak stayed at 1.8 GB and its tests within 11 min, so the
# ask holds 1.5 times the peak; 287 rose to 2.4 GB, and 291 to 412 to 3.0 to 4.0 GB of the 4 GB
# limit in 23 to 39 min, two of them losing MongoDB for minutes (dmw-gate-focused-2912df2b-18fb4ecf
# and -2cf46e46-f1354d34).
FOCUSED_MODULES: Final = 250
# The shipped library's modules run apart from any focused selection, in the library shard's job
# and at its measured ask (SHARD_ASKS), as a large selection's do: they peak where the focused
# lane can't. In the package logs of 15 Nov to 20 Dec 2026, 363 focused jobs (failed ones: a log
# shows a job's selection only then) show what they selected. All 20 the fleet ended "killed
# (signal 15)" had 12 to 14 of these modules, and none of the 334 with fewer; jobs that ended
# with a reading peaked at up to 3.9 GB anonymous of the 4.0 GB limit with 12 or more, 2.9 with
# 1 to 5, and 2.3 with none (gate-tool-1220, #303). The cost is the library replay
# (time_limits.py, PRV-156). The rest of the selection stays in the focused job ("rest" here).
LIBRARY_APART: Final[Mapping[str, tuple[str, ...]]] = {"library": SHARDS["library"], "rest": ()}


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
    """The shard whose most specific path holds a selected path (a test's `path::name` by its
    path); `rest` for one that none holds."""
    path = test.split("::", 1)[0]
    holding = [(len(p), name) for name, paths in shards.items() for p in paths if lies_in(path, p)]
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


def focused_parts(
    focused: Sequence[str], server_tests: frozenset[str] | None
) -> list[tuple[str, tuple[str, ...], tuple[str, ...]]]:
    """A focused selection by job: each part's shard ("" for the focused lane's job), its paths
    and its ignores. The shipped library's modules apart (LIBRARY_APART); above FOCUSED_MODULES,
    counted where the tip's `server_tests` are known, as the merge gate's shards run: each path in
    the part of the shard holding it, and another shard's path inside a selected folder in that
    shard's part, not the folder's."""
    split = server_tests is not None and held_modules(focused, server_tests) > FOCUSED_MODULES
    shards = SHARDS if split else LIBRARY_APART
    parts: dict[str, list[str]] = {}
    for test in focused:
        parts.setdefault(shard_holding(test, shards), []).append(test)
    for name, paths in list(parts.items()):
        for inner in nested(name, paths, shards):
            if inner not in (moved := parts.setdefault(shard_holding(inner, shards), [])):
                moved.append(inner)
    return [
        ("" if name == "rest" and not split else name, tuple(paths), nested(name, paths, shards))
        for name, paths in parts.items()
    ]
