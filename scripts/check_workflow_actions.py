"""Check that every `uses: owner/repo@ref` in .github/workflows resolves on GitHub.

A workflow whose action reference does not exist fails at "Set up job" on every push
(this happened with `astral-sh/setup-uv@v10`). Run `just check-ci` before pushing a
change to .github/workflows. Needs the GitHub CLI (`gh`) and network access, so it is
not part of `just check`.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
USES = re.compile(r"^\s*-?\s*uses:\s*([\w.-]+/[\w.-]+)(?:/[\w./-]+)?@([\w.-]+)\s*$")


def ref_exists(repository: str, ref: str) -> bool:
    for kind in ("tags", "heads"):
        result = subprocess.run(
            ["gh", "api", f"repos/{repository}/git/ref/{kind}/{ref}", "--silent"],
            capture_output=True,
            check=False,
        )
        if result.returncode == 0:
            return True
    result = subprocess.run(
        ["gh", "api", f"repos/{repository}/commits/{ref}", "--silent"],
        capture_output=True,
        check=False,
    )
    return result.returncode == 0


def main() -> int:
    references: set[tuple[str, str]] = set()
    for workflow in sorted(WORKFLOWS.glob("*.y*ml")):
        for line in workflow.read_text(encoding="utf-8").splitlines():
            match = USES.match(line)
            if match:
                references.add((match.group(1), match.group(2)))
    missing = [f"{repository}@{ref}" for repository, ref in sorted(references) if not ref_exists(repository, ref)]
    for repository, ref in sorted(references):
        print(f"{'missing' if f'{repository}@{ref}' in missing else 'ok':8} {repository}@{ref}")
    if missing:
        print(f"\n{len(missing)} action reference(s) do not resolve; every run using them would fail.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
