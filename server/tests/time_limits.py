"""Each test's time bound (a pytest plugin; tests/conftest.py loads it). The run's
`faulthandler_timeout` (the gate's TEST_TIMEOUT_SECONDS) bounds every test; a test may get a
longer one, never a shorter one. The bound covers the test's fixtures as well as its call: a
session fixture's setup is paid by the first test that uses it. A longer bound is written into
the JUnit report (BOUND_PROPERTY), where the gate's near-limit warning reads it (outcomes.py)."""

from __future__ import annotations

import faulthandler
from typing import TYPE_CHECKING, Final

import pytest

# pytest's own copy of the real stderr, which its hang guard writes to (pytest 9.1). Private: a
# pytest release that moves it breaks this import, and so every run, at once.
from _pytest.faulthandler import fault_handler_stderr_fd_key

from tests.support import LIBRARY_INSTALL_MARKER

if TYPE_CHECKING:
    from collections.abc import Iterator

TIME_LIMIT_MARKER: Final = "time_limit"
BOUND_PROPERTY: Final = "dmw_gate_time_limit"
"""A test's longer bound in its JUnit properties; scripts/gate_runner/outcomes.py, which runs on
bare Python and can't import this module, keeps a literal copy that its test compares."""
LIBRARY_INSTALL_SECONDS: Final = 3000.0
"""PRV-156 (orchestrator, 19 Dec 2026): the bound of every `library_install` test. Above the
gate's 1500 s because each install replays the shipped library's 96 versions, and each version's
check run re-reasons the whole process graph (0.9 s at the first, 8.5 s at the last; fleet
results dmw-proposal-profile-0f31cb90-rows). On khaleesi-wsl four such tests passed in 1295 to
1347 s, the RG-like upgrade 1719 s, and the shared install alone ran past 1500 s in setup
(dmw-gate-server-library-dca38f6a-*, dmw-gate-focused-85751966-*, 19 Dec). About twice the
slowest pass; the shared install's own bound (SHIPPED_LOAD_BOUND_SECONDS, 1800 s) ends a hung
start first. Exit: back to the run's bound when the library replay's cost is fixed (a replay
checks only the version it ends at: the ADR-0037 amendment, or the check engine)."""


def longer_limit(item: pytest.Item) -> float | None:
    """`item`'s bound in seconds where it is longer than the run's, else None (also where the run
    sets none: `faulthandler_timeout` 0)."""
    configured = float(item.config.getini("faulthandler_timeout") or 0.0)
    if configured <= 0:
        return None
    named = item.get_closest_marker(TIME_LIMIT_MARKER)
    installs = item.get_closest_marker(LIBRARY_INSTALL_MARKER) is not None
    seconds = max(
        float(named.args[0]) if named is not None else 0.0,
        LIBRARY_INSTALL_SECONDS if installs else 0.0,
    )
    return seconds if seconds > configured else None


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item: pytest.Item) -> Iterator[None]:
    """Arms the hang guard again with `item`'s longer bound when its setup starts, and records
    that bound for the report. pytest's
    faulthandler plugin arms it with the run's bound around setup, call and teardown and cancels
    it when the test's protocol ends; armed here, the longer bound covers all three. The dump
    goes where pytest's own goes, its copy of the real stderr (output capture holds fd 2 during
    a test), with the run's exit setting."""
    seconds = longer_limit(item)
    if seconds is not None:
        item.user_properties.append((BOUND_PROPERTY, f"{seconds:g}"))
        faulthandler.dump_traceback_later(
            seconds,
            file=item.config.stash[fault_handler_stderr_fd_key],
            exit=bool(item.config.getini("faulthandler_exit_on_timeout")),
        )
    return (yield)
