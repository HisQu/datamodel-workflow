"""Keep a local AGENTS.md short: every agent reads it whole at the start of every session.

Johannes, 26 Oct 2026: "make the limit 200 lines". Details belong in the skills, the component
specs and the ADRs, which agents read when a task needs them. When DMW's rules move to Lords
Command, this limit moves with them.

AGENTS.md is kept outside the repository (.gitignore, 16 Dec 2026): the check passes when no
local copy is present and checks the copy when one is.

Run from the repository root (`just check-agents-size`). Standard library only.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

AGENTS_FILE: Final = Path("AGENTS.md")
LIMIT_LINES: Final = 200


def main() -> int:
    if not AGENTS_FILE.is_file():
        print(f"{AGENTS_FILE}: no local copy, nothing to check.")
        return 0
    lines = len(AGENTS_FILE.read_text(encoding="utf-8").splitlines())
    if lines > LIMIT_LINES:
        print(
            f"{AGENTS_FILE} has {lines} lines; the limit is {LIMIT_LINES}. "
            "Move details into a skill, a component spec or an ADR, and link to it."
        )
        return 1
    print(f"{AGENTS_FILE}: {lines} of {LIMIT_LINES} lines.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
