"""The justfile's static checks, one phase each: the static lane's stage (plan.py), and
`just check-leaves`."""

from __future__ import annotations

import json
import sys
from typing import TYPE_CHECKING, Final, TextIO

from .common import CHECK_RECIPE, GateError, run, tool

if TYPE_CHECKING:
    from pathlib import Path

    from .phases import PhaseLog

SERVER_TESTS_RECIPE: Final = "check-server-tests"
"""The database-free server tests: the static lane runs them only with its DB_FREE_TESTS
stage, as a builder's gate does; a full gate's server lane runs the whole suite."""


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
            with phases.phase(recipe) as phase:
                run([tool("just"), recipe], snapshot, environment, output=output, phase=phase)
        except GateError as failure:
            if not keep_going:
                raise
            print(failure, file=sys.stdout if output is None else output, flush=True)
            failed.append(recipe)
    if failed:
        message = f"{len(failed)} of {len(recipes)} recipes failed: {', '.join(failed)}"
        raise GateError(message)
