"""Run the same offline test profile locally and in CI."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    return subprocess.call(
        [
            sys.executable,
            "-m",
            "pytest",
            "-m",
            "not integration",
            *sys.argv[1:],
        ],
        cwd=Path(__file__).resolve().parents[1],
    )


if __name__ == "__main__":
    raise SystemExit(main())
