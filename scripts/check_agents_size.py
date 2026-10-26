"""Keep AGENTS.md short: every agent reads it whole at the start of every session.

Johannes, 26 Oct 2026: "make the limit 200 lines". Details belong in the skills, the component
specs and the ADRs, which agents read when a task needs them. When DMW's rules move to Lords
Command, this limit moves with them.

Run from the repository root (`just check-agents-size`). Standard library only.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Final

AGENTS_FILE: Final = Path("AGENTS.md")
LIMIT_LINES: Final = 200


def main() -> int:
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
