# ruff: noqa: T201
"""The justfile's static checks, one phase each: the static lane's stage (plan.py), and
`just check-leaves`."""

from __future__ import annotations

import io
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Final, TextIO

from .common import CHECK_RECIPE, GateError, run, tool
from .phases import PhaseStatus

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from .phases import PhaseLog

QUICK_GROUP: Final = "quick"
"""The static leaves that take seconds and need no installed packages, marked in the justfile: a
builder's gate runs them on its own PC before it submits anything (cli.quick_checks)."""
SERVER_TESTS_RECIPE: Final = "check-server-tests"
"""The database-free server tests: the static lane runs them only with its DB_FREE_TESTS
stage, as a builder's gate does; a full gate's server lane runs the whole suite."""


def check_recipes(snapshot: Path, *, group: str | None = None) -> list[str]:
    """The recipes `just CHECK_RECIPE` runs, in its order, as the snapshot's justfile says: a
    recipe without a body stands for its dependencies, and just runs a recipe once. With
    `group`, only the leaves the justfile marks `[group(...)]` with it (QUICK_GROUP)."""
    dump = json.loads(run([tool("just"), "--dump", "--dump-format", "json"], snapshot, quiet=True))
    recipes: dict[str, dict[str, list[dict[str, str]]]] = dump["recipes"]

    def leaves(name: str) -> list[str]:
        recipe = recipes[name]
        if recipe["body"]:
            return [name]
        return [
            leaf for dependency in recipe["dependencies"] for leaf in leaves(dependency["recipe"])
        ]

    found = list(dict.fromkeys(leaves(CHECK_RECIPE)))
    if group is None:
        return found
    return [leaf for leaf in found if {"group": group} in recipes[leaf]["attributes"]]


def run_static_checks(  # noqa: PLR0913 - the one way the static leaves run
    snapshot: Path,
    phases: PhaseLog,
    environment: dict[str, str] | None = None,
    *,
    keep_going: bool = False,
    recipes: list[str] | None = None,
    parallel: int = 1,
) -> None:
    """Each recipe as its own phase, in order; the first failure ends them, as in just. With
    `keep_going` (the gate's static lane, `just check-leaves`), every recipe runs and the
    failures end the run after; with `parallel` above 1 too (the gate's static lane), the
    first recipe runs alone and the others that many at a time, each one's output printed whole
    when it ends. `recipes`, a subset in their order, leaves out those `just check-leaves` may
    reuse; the gate runs every applicable leaf."""
    recipes = check_recipes(snapshot) if recipes is None else recipes

    def passed(recipe: str, output: TextIO | None = None) -> bool:
        try:
            with phases.phase(recipe) as phase:
                run([tool("just"), recipe], snapshot, environment, output=output, phase=phase)
        except GateError as failure:
            if not keep_going:
                raise
            print(failure, file=output, flush=True)
            return False
        return True

    if keep_going and parallel > 1 and recipes:
        # The justfile's first, check-generated, names a stale generated file before the
        # typechecks that read it run.
        failed = [] if passed(recipes[0]) else recipes[:1]
        failed += _side_by_side(recipes[1:], parallel, passed, phases)
    else:
        failed = [recipe for recipe in recipes if not passed(recipe)]
    if failed:
        message = f"{len(failed)} of {len(recipes)} recipes failed: {', '.join(failed)}"
        raise GateError(message)


def _side_by_side(
    recipes: list[str], workers: int, passed: Callable[[str, TextIO], bool], phases: PhaseLog
) -> list[str]:
    """The failed of `recipes`, run `workers` at a time; an interrupt stops what runs."""
    printing = threading.Lock()

    def buffered(recipe: str) -> bool:
        output = io.StringIO()
        outcome = passed(recipe, output)
        with printing:
            print(f"\n== {recipe}: {'passed' if outcome else 'FAILED'}", flush=True)
            print(output.getvalue(), end="", flush=True)
        return outcome

    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        outcomes = dict(zip(recipes, pool.map(buffered, recipes), strict=True))
    except BaseException:
        pool.shutdown(wait=False, cancel_futures=True)
        for phase in phases.phases:
            phase.stop()
        raise
    finally:
        pool.shutdown()
    return [recipe for recipe in recipes if not outcomes[recipe]]


def leaf_table(leaves: list[str], phases: PhaseLog, reused: Mapping[str, str] | None = None) -> str:
    """Each leaf in its order, with its exit code and seconds, or the commit a reused one passed
    at: what `just check-leaves` and the gate's static lane end with."""
    reused = reused or {}
    ran = {phase.name: phase for phase in phases.phases}
    lines = [f"{'exit':>4}  {'seconds':>7}  recipe"]
    for leaf in leaves:
        if leaf in reused:
            lines.append(f"{'-':>4}  {'-':>7}  {leaf}  skipped, passed at {reused[leaf]}")
        elif (phase := ran.get(leaf)) is not None:
            failed = "  FAILED" if phase.status is PhaseStatus.FAILED else ""
            lines.append(f"{phase.exit_code!s:>4}  {phase.wall_seconds or 0:>7.0f}  {leaf}{failed}")
    return "\n".join(lines)
