# ruff: noqa: T201
"""The static checks, run beside the server tests: they share no files or services."""

from __future__ import annotations

import contextlib
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

from .common import CHECK_RECIPE, STATIC_CHECKS_LOG, GateError, run, tool

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@contextlib.contextmanager
def static_checks_beside(snapshot: Path) -> Iterator[None]:
    """`just check-except-server-tests` in the background while the body runs.

    Its output goes to a log, printed whole when it ends, so it never interleaves with the
    tests'. The gate fails if it failed; a failure of the body is reported first."""
    log = snapshot / STATIC_CHECKS_LOG
    print(f"\n$ just {CHECK_RECIPE}  (beside the server tests; printed when done)", flush=True)
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=1) as pool, log.open("w", encoding="utf-8") as stream:
        checks = pool.submit(run, [tool("just"), CHECK_RECIPE], snapshot, output=stream)
        try:
            yield
        finally:
            failure = checks.exception()
            stream.flush()
            verdict = "passed" if failure is None else f"FAILED: {failure}"
            print(f"\n--- just {CHECK_RECIPE}, {time.monotonic() - started:.0f} s ---", flush=True)
            print(log.read_text(encoding="utf-8"), end="", flush=True)
            print(f"--- just {CHECK_RECIPE} {verdict} ---", flush=True)
    if failure is not None:
        message = f"static checks failed: {failure}"
        raise GateError(message)
