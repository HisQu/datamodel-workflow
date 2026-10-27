# ruff: noqa: T201
"""The static checks: the recipes `just check-except-server-tests` stands for, one phase each,
run beside the server tests (they share no files or services) or alone (`--static-only`)."""

from __future__ import annotations

import contextlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Final, TextIO

from .common import CHECK_RECIPE, STATIC_CHECKS_LOG, GateError, run, tool

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from .phases import PhaseLog

BRANCH: Final = "static"


def check_recipes(snapshot: Path) -> list[str]:
    """The recipes `just CHECK_RECIPE` runs, in its order, as the snapshot's justfile says: a
    recipe without a body stands for its dependencies."""
    dump = json.loads(run([tool("just"), "--dump", "--dump-format", "json"], snapshot, quiet=True))
    recipes: dict[str, dict[str, object]] = dump["recipes"]

    def leaves(name: str) -> list[str]:
        recipe = recipes[name]
        if recipe["body"]:
            return [name]
        dependencies = recipe["dependencies"]
        assert isinstance(dependencies, list)  # noqa: S101 - just's dump format
        return [leaf for dependency in dependencies for leaf in leaves(dependency["recipe"])]

    # just runs a recipe once, however often it is named.
    return list(dict.fromkeys(leaves(CHECK_RECIPE)))


def run_static_checks(snapshot: Path, phases: PhaseLog, output: TextIO | None = None) -> None:
    """Each recipe as its own phase, in order; the first failure ends them, as in just."""
    for recipe in check_recipes(snapshot):
        with phases.phase(recipe, BRANCH) as phase:
            run([tool("just"), recipe], snapshot, output=output, phase=phase)


@contextlib.contextmanager
def static_checks_beside(snapshot: Path, phases: PhaseLog) -> Iterator[None]:
    """The static checks in the background while the body runs.

    Their output goes to a log, printed whole when they end, so it never interleaves with the
    tests'. The gate fails if they failed; a failure of the body is reported first."""
    log = snapshot / STATIC_CHECKS_LOG
    print(f"\n$ just {CHECK_RECIPE}  (beside the server tests; printed when done)", flush=True)
    finished: list[float] = []

    def checks(stream: TextIO) -> None:
        started = time.monotonic()
        try:
            run_static_checks(snapshot, phases, stream)
        finally:
            finished.append(time.monotonic() - started)

    with ThreadPoolExecutor(max_workers=1) as pool, log.open("w", encoding="utf-8") as stream:
        future = pool.submit(checks, stream)
        try:
            yield
        finally:
            failure = future.exception()
            stream.flush()
            verdict = "passed" if failure is None else f"FAILED: {failure}"
            # Their own time, not the body's: they may end long before the tests.
            print(f"\n--- just {CHECK_RECIPE}, {finished[0]:.0f} s ---", flush=True)
            print(log.read_text(encoding="utf-8"), end="", flush=True)
            print(f"--- just {CHECK_RECIPE} {verdict} ---", flush=True)
    if failure is not None:
        message = f"static checks failed: {failure}"
        raise GateError(message)
