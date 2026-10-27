# ruff: noqa: T201
"""The static checks: the recipes `just check-except-server-tests` stands for, one phase each,
run beside the server tests (they share no files or services) or alone (`--static-only`). A
recipe that passed on the same inputs before is reused, not run again (reuse.py)."""

from __future__ import annotations

import contextlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, TextIO

from .common import CHECK_RECIPE, STATIC_CHECKS_LOG, GateError, run, tool
from .reuse import ReuseCache

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from .phases import PhaseLog

BRANCH: Final = "static"


@dataclass(frozen=True, slots=True)
class Justfile:
    """The snapshot's justfile as just reads it (`just --dump --dump-format json`)."""

    recipes: dict[str, dict[str, object]]
    settings: object
    assignments: object

    @classmethod
    def read(cls, snapshot: Path) -> Justfile:
        argv = [tool("just"), "--dump", "--dump-format", "json"]
        dump = json.loads(run(argv, snapshot, quiet=True))
        return cls(dump["recipes"], dump["settings"], dump["assignments"])

    def leaves(self, name: str) -> list[str]:
        """The recipes `just <name>` runs, in its order: a recipe without a body stands for its
        dependencies, and just runs a recipe once, however often it is named."""

        def expand(current: str) -> list[str]:
            recipe = self.recipes[current]
            if recipe["body"]:
                return [current]
            dependencies = recipe["dependencies"]
            assert isinstance(dependencies, list)  # noqa: S101 - just's dump format
            return [leaf for dependency in dependencies for leaf in expand(dependency["recipe"])]

        return list(dict.fromkeys(expand(name)))

    def identity(self, name: str) -> str:
        """The recipe with the settings and variables it runs under, for a reuse key."""
        recipe = {
            "recipe": self.recipes[name],
            "settings": self.settings,
            "assignments": self.assignments,
        }
        return json.dumps(recipe, sort_keys=True)  # noqa: TID251 - a digest input, never shown


def run_static_checks(
    snapshot: Path, phases: PhaseLog, *, fresh: bool, output: TextIO | None = None
) -> None:
    """Each recipe as its own phase, in order, unless it reuses an earlier pass; the first
    failure ends them, as in just."""
    stream = sys.stdout if output is None else output
    justfile = Justfile.read(snapshot)
    cache = ReuseCache.open(snapshot, fresh=fresh)
    if cache.refused is not None:
        print(f"\nNo check reuses an earlier pass: {cache.refused}.", file=stream, flush=True)
    for recipe in justfile.leaves(CHECK_RECIPE):
        key = cache.key(recipe, justfile.identity(recipe))
        earlier = None if key is None else cache.earlier(recipe, key)
        if earlier is not None:
            phases.reused(recipe, BRANCH, earlier)
            shown = f"passed in {earlier['run_id']} at {earlier['commit']} on the same inputs"
            print(f"\n$ just {recipe}  (reused: {shown})", file=stream, flush=True)
            continue
        with phases.phase(recipe, BRANCH) as phase:
            run([tool("just"), recipe], snapshot, output=output, phase=phase)
        if key is not None and phase.ended_at is not None:
            cache.record(recipe, key, phases.run_id, phases.commit, phase.ended_at)


@contextlib.contextmanager
def static_checks_beside(snapshot: Path, phases: PhaseLog, *, fresh: bool) -> Iterator[None]:
    """The static checks in the background while the body runs.

    Their output goes to a log, printed whole when they end, so it never interleaves with the
    tests'. The gate fails if they failed; a failure of the body is reported first."""
    log = snapshot / STATIC_CHECKS_LOG
    print(f"\n$ just {CHECK_RECIPE}  (beside the server tests; printed when done)", flush=True)
    finished: list[float] = []

    def checks(stream: TextIO) -> None:
        started = time.monotonic()
        try:
            run_static_checks(snapshot, phases, fresh=fresh, output=stream)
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
