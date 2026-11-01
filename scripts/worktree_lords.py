"""Lords Command's copies in a package worktree, taken back before `just wt retire` moves the tree
(scripts/worktrees.py; PI-13). Only Lords knows which copies are its own: `lords uninstall --repo
v2 --place <tree>` removes each that is still as it wrote it, with its record, and answers in JSON
whether any record of the tree remains (Harness notes, 2026-11-01-lords-uninstall-place.md, Q2 and
Q10). It takes the tree only while it is in .local/wt, so it runs before the move. A retire
refuses on any answer but "none remains", and when Lords can't run or doesn't answer in time."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Final

from gate_runner.common import capture
from worktree_guards import Refused

# Lords' binary in its own home, the default of its `--home`.
LORDS: Final = (
    Path.home() / ".lords-command" / "bin" / ("lords.exe" if sys.platform == "win32" else "lords")
)
# The name Lords' private stack gives this repository.
REPOSITORY: Final = "v2"
# Its dry run of a package worktree took 3.4 to 5.3 s (Lords' Q9; 1 Nov here); its post-checkout
# hook gives `lords sync` of a new worktree 120 s.
DEADLINE_SECONDS: Final = 120
# Its action for a copy it takes back whole; from an instructions file with other text in it, it
# takes only its block.
WHOLE: Final = "remove"


def take_back(tree: Path, *, apply: bool) -> frozenset[str]:
    """What of `tree` Lords takes back whole, or with `apply` took back: paths relative to the
    tree, spelled as git spells them. Refused unless Lords answers that no record of the tree
    remains; a copy it keeps, such as a changed one, waits for a person."""
    command = [str(LORDS), "uninstall", "--repo", REPOSITORY, "--place", str(tree)]
    command += ["--apply", "--json"] if apply else ["--json"]
    try:
        answer = capture(command, timeout=DEADLINE_SECONDS)
    except subprocess.TimeoutExpired as error:
        message = f"Lords didn't answer within {DEADLINE_SECONDS} s: {shlex.join(command)}"
        raise Refused(message) from error
    except OSError as error:
        message = f"Lords can't run ({error}), so nothing of {tree} is taken back"
        raise Refused(message) from error
    try:
        told = json.loads(answer.stdout)
        kept = [f"{each['path']}: {each['note']}" for each in told.get("remaining") or []]
        planned = told.get("planned") or []
        whole = [Path(each["path"]) for each in planned if each["action"] == WHOLE]
        readable = told["exit"] == answer.returncode
    except (ValueError, TypeError, KeyError, AttributeError):
        told, kept, whole, readable = {}, [], [], False
    if not readable:
        text = answer.stdout.strip()[:200]
        message = f"Lords' answer can't be read (exit {answer.returncode}): {text!r}"
        raise Refused(message)
    if answer.returncode == 1:
        message = f"Lords keeps records of {tree}; a person decides, then retires it again:\n  "
        raise Refused(message + "\n  ".join(kept))
    if answer.returncode != 0:
        message = f"Lords refused {tree} (exit {answer.returncode}): {told.get('error')}"
        raise Refused(message)
    # A path Lords spells outside the tree is left out, so the guards still see it.
    inside = [path for path in whole if path.is_relative_to(tree)]
    return frozenset(path.relative_to(tree).as_posix() for path in inside)
