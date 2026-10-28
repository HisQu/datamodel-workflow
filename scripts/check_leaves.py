# ruff: noqa: T201
"""`just check-leaves`: each recipe `just check-except-server-tests` stands for, run once in its
order, without stopping at a failure, so one round finds every failing check.

The recipes are the gate's (gate_runner/static_checks.py). Each one's exit code is printed as it
ends and again in a table at the end; any failure makes the exit code 1."""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

from gate_runner.common import CHECK_RECIPE, ROOT, tool
from gate_runner.static_checks import check_recipes


def run_leaves(directory: Path) -> int:
    just = tool("just")
    leaves = check_recipes(directory)
    outcomes: list[tuple[str, int, float]] = []
    for number, leaf in enumerate(leaves, start=1):
        print(f"\n=== just {leaf} ({number}/{len(leaves)})", flush=True)
        started = time.monotonic()
        code = subprocess.run([just, leaf], cwd=directory, check=False).returncode  # noqa: S603
        seconds = time.monotonic() - started
        outcomes.append((leaf, code, seconds))
        print(f"=== {leaf}: exit {code}, {seconds:.0f} s", flush=True)
    failed = [leaf for leaf, code, _ in outcomes if code != 0]
    print(f"\njust {CHECK_RECIPE}, leaf by leaf: {len(failed)} of {len(leaves)} failed")
    print(f"{'exit':>4}  {'seconds':>7}  recipe")
    for leaf, code, seconds in outcomes:
        print(f"{code:>4}  {seconds:>7.0f}  {leaf}{'  FAILED' if code != 0 else ''}")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--directory", type=Path, default=ROOT, help="the checkout whose justfile to run"
    )
    return run_leaves(parser.parse_args().directory)


if __name__ == "__main__":
    sys.exit(main())
