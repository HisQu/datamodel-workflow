"""Check that every `uses: owner/repo@ref` in .github/workflows resolves on GitHub.

A workflow whose action reference does not exist fails at "Set up job" on every push
(this happened with `astral-sh/setup-uv@v10`). Run `just check-ci` before pushing a
change to .github/workflows. Needs the GitHub CLI (`gh`) and network access, so it is
not part of `just check`. A lookup GitHub answers with anything but "not found" (a
rejected token, no network) stops the check instead of calling the reference missing.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
USES = re.compile(r"^\s*-?\s*uses:\s*([\w.-]+/[\w.-]+)(?:/[\w./-]+)?@([\w.-]+)\s*$")
# gh's answer for a ref or commit that does not exist; 422 is a ref that cannot be a commit.
NOT_FOUND = re.compile(r"\(HTTP (404|422)\)")


class LookupFailedError(Exception):
    """GitHub could not be asked; nothing is known about the reference."""


def _found(path: str) -> bool:
    command = ["gh", "api", path, "--silent"]
    result = subprocess.run(command, capture_output=True, check=False, text=True)
    if result.returncode == 0:
        return True
    if NOT_FOUND.search(result.stderr):
        return False
    reason = result.stderr.strip() or f"exit code {result.returncode}"
    raise LookupFailedError(f"gh api {path}: {reason}")


def ref_exists(repository: str, ref: str) -> bool:
    refs = (f"repos/{repository}/git/ref/{kind}/{ref}" for kind in ("tags", "heads"))
    return any(_found(path) for path in refs) or _found(f"repos/{repository}/commits/{ref}")


def main() -> int:
    references: set[tuple[str, str]] = set()
    for workflow in sorted(WORKFLOWS.glob("*.y*ml")):
        for line in workflow.read_text(encoding="utf-8").splitlines():
            match = USES.match(line)
            if match:
                references.add((match.group(1), match.group(2)))
    try:
        missing = [
            f"{repository}@{ref}"
            for repository, ref in sorted(references)
            if not ref_exists(repository, ref)
        ]
    except LookupFailedError as error:
        print(f"Could not check the action references: {error}")
        print("Check `gh auth status`, and that no GH_TOKEN or GITHUB_TOKEN overrides its login.")
        return 2
    for repository, ref in sorted(references):
        print(f"{'missing' if f'{repository}@{ref}' in missing else 'ok':8} {repository}@{ref}")
    if missing:
        print(f"\n{len(missing)} action reference(s) do not resolve; every run using them would fail.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
