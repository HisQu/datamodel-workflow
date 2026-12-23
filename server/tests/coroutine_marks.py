"""A test that carries the asyncio mark but is no coroutine function fails (a pytest plugin;
tests/conftest.py loads it). pytest-asyncio only warns about one when it calls it, so a test
skipped here (a Linux-only or MongoDB test on Windows) showed the slip first in a gate's Linux
lane, twice by 20 Dec 2026 (#303). Marked at collection, it fails at its setup before any skip
is decided, on every platform."""

from __future__ import annotations

import inspect
from typing import Final

import pytest

ASYNCIO_MARKER: Final = "asyncio"
_NOT_A_COROUTINE: Final = pytest.StashKey[str]()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        function = getattr(item, "obj", None)
        if item.get_closest_marker(ASYNCIO_MARKER) and not inspect.iscoroutinefunction(function):
            item.stash[_NOT_A_COROUTINE] = (
                f"{item.nodeid} carries the {ASYNCIO_MARKER} mark (its own or its module's "
                "`pytestmark`) but is not a coroutine function: make it `async def` or drop "
                "the mark (tests/coroutine_marks.py)"
            )


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    """Before pytest's own skip marks are read (tryfirst; a conftest plugin registers after
    pytest's skipping plugin, so it comes first among tryfirst hooks)."""
    if (reason := item.stash.get(_NOT_A_COROUTINE, None)) is not None:
        pytest.fail(reason, pytrace=False)
