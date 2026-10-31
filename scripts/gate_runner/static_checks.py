# ruff: noqa: T201
"""The justfile's static checks, one phase each: alone (the `linux` lane), or beside the full
server suite with its server-test leaf omitted."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Final, TextIO

from .common import CHECK_RECIPE, STATIC_CHECKS_LOG, GateError, run, tool

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from .phases import PhaseLog

BRANCH: Final = "static"
WORKERS_BESIDE_TESTS: Final = "2"
"""The worker budget (CHECK_WORKERS, justfile) of the checks beside the server tests: their
Vitest runs would otherwise take every CPU the tests and databases need."""
SERVER_TESTS_RECIPE: Final = "check-server-tests"
"""The full gate runs these tests beside the static checks, against its databases."""


def check_recipes(snapshot: Path) -> list[str]:
    """The recipes `just CHECK_RECIPE` runs, in its order, as the snapshot's justfile says: a
    recipe without a body stands for its dependencies, and just runs a recipe once."""
    dump = json.loads(run([tool("just"), "--dump", "--dump-format", "json"], snapshot, quiet=True))
    recipes: dict[str, dict[str, list[dict[str, str]]]] = dump["recipes"]

    def leaves(name: str) -> list[str]:
        recipe = recipes[name]
        if recipe["body"]:
            return [name]
        return [
            leaf for dependency in recipe["dependencies"] for leaf in leaves(dependency["recipe"])
        ]

    return list(dict.fromkeys(leaves(CHECK_RECIPE)))


def run_static_checks(  # noqa: PLR0913 - the one way the static checks run, gate and check-leaves
    snapshot: Path,
    phases: PhaseLog,
    output: TextIO | None = None,
    environment: dict[str, str] | None = None,
    *,
    keep_going: bool = False,
    recipes: list[str] | None = None,
) -> None:
    """Each recipe as its own phase, in order; the first failure ends them, as in just. With
    `keep_going` (`just check-leaves`), every recipe runs and the failures end the run after.
    `recipes`, a subset in their order, leaves out those `just check-leaves` may reuse; the gate
    runs every applicable leaf."""
    recipes = check_recipes(snapshot) if recipes is None else recipes
    failed: list[str] = []
    for recipe in recipes:
        try:
            with phases.phase(recipe, BRANCH) as phase:
                run([tool("just"), recipe], snapshot, environment, output=output, phase=phase)
        except GateError as failure:
            if not keep_going:
                raise
            print(failure, file=sys.stdout if output is None else output, flush=True)
            failed.append(recipe)
    if failed:
        message = f"{len(failed)} of {len(recipes)} recipes failed: {', '.join(failed)}"
        raise GateError(message)


@contextlib.contextmanager
def static_checks_beside(snapshot: Path, phases: PhaseLog) -> Iterator[None]:
    """The static checks in the background while the body runs.

    Their output goes to a log, printed whole when they end, so it never interleaves with the
    tests'. Their failure stops the main branch and is the gate's verdict."""
    log = snapshot / STATIC_CHECKS_LOG
    print(f"\n$ just {CHECK_RECIPE}  (beside the server tests; printed when done)", flush=True)
    finished: list[float] = []

    def checks(stream: TextIO) -> None:
        started = time.monotonic()
        try:
            environment = {**os.environ, "CHECK_WORKERS": WORKERS_BESIDE_TESTS}
            recipes = [
                recipe for recipe in check_recipes(snapshot) if recipe != SERVER_TESTS_RECIPE
            ]
            run_static_checks(snapshot, phases, stream, environment, recipes=recipes)
        except BaseException as failure:
            phases.stop_main(f"static checks failed: {failure}")
            raise
        finally:
            finished.append(time.monotonic() - started)

    stopped_body: BaseException | None = None
    with ThreadPoolExecutor(max_workers=1) as pool, log.open("w", encoding="utf-8") as stream:
        future = pool.submit(checks, stream)
        try:
            yield
        except BaseException as error:
            if phases.stopped is None:
                raise
            stopped_body = error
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
        # The stopped body's own failure, a cleanup that failed, stays in the verdict (r1 S1).
        if stopped_body is not None and not str(stopped_body).endswith(str(phases.stopped)):
            message += f"\nthen: {stopped_body}"
        raise GateError(message) from stopped_body
