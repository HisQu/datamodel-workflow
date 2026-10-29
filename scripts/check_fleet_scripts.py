# ruff: noqa: T201
"""Every shell script the fleet runs on a Linux host parses (`sh -n`), so a quote slip fails here
and not in every Linux fleet job. On 29 Oct 2026 an apostrophe inside the single-quoted awk program
of scripts/fleet/install-toolchain.sh did exactly that.

Run from the repository root (`just check-fleet-scripts`). Standard library only.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final

FLEET_SCRIPTS: Final = Path("scripts/fleet")


def find_sh() -> str:
    """`sh` from the PATH, else the one Git for Windows ships beside git."""
    if found := shutil.which("sh"):
        return found
    git = shutil.which("git")
    bundled = Path(git).resolve().parents[1] / "usr" / "bin" / "sh.exe" if git else None
    if bundled is not None and bundled.is_file():
        return str(bundled)
    message = "no `sh` found: the fleet scripts can't be parsed (Git for Windows has usr/bin/sh)"
    raise SystemExit(message)


def problems(root: Path) -> list[str]:
    """One line per script `sh -n` rejects, or per missing script folder."""
    scripts = sorted((root / FLEET_SCRIPTS).glob("*.sh"))
    if not scripts:
        return [f"{FLEET_SCRIPTS}: no *.sh found, so the check would pass on any tree"]
    sh = find_sh()
    found = []
    for script in scripts:
        parsed = subprocess.run(  # noqa: S603 - argv built here, no shell
            [sh, "-n", str(script)], capture_output=True, text=True, check=False
        )
        if parsed.returncode != 0:
            found.append(f"{script.relative_to(root).as_posix()}: {parsed.stderr.strip()}")
    return found


def main() -> int:
    found = problems(Path.cwd())
    for line in found:
        print(line)
    if not found:
        print(f"{FLEET_SCRIPTS}: every script parses.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
