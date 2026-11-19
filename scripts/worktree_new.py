"""`just wt new` (scripts/worktrees.py): a package worktree from origin/v2, with its owner file
beside it, installing nothing. Moved out of worktrees.py as it was (gate-tool-lanes, 19 Nov)."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from gate_runner.levels import INTEGRATION_REF
from worktree_guards import BESIDE, Refused, git, succeeds, worktree_root
from worktree_listing import today
from worktree_marks import RETIRED_FOLDER, RETIRED_MARK

if TYPE_CHECKING:
    import datetime
    from pathlib import Path


def toml_string(value: str) -> str:
    """A TOML basic string; `main` refuses control characters in what goes into one."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def new(repository: Path, package: str, owner: str, expires: datetime.date) -> None:
    root = worktree_root(repository)
    tree, branch = root / package, f"wt/{package}"
    if any(os.path.lexists(root / f"{package}{suffix}") for suffix in ("", *BESIDE)):
        message = f"{tree}, or a file or folder beside it, exists already"
        raise Refused(message)
    later = "choose another name, or wait for its purge (`just wt purge` says when)"
    if succeeds(repository, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"):
        message = f"{branch} exists already: {package} may be retired; {later}"
        raise Refused(message)
    if os.path.lexists(root.parent / RETIRED_FOLDER / f"{package}{RETIRED_MARK}"):
        message = f"an earlier {package} is still retired: {later}"
        raise Refused(message)
    base = git(repository, "rev-parse", "--short", INTEGRATION_REF).strip()
    git(repository, "worktree", "add", "--quiet", "-b", branch, str(tree), INTEGRATION_REF)
    fields = {
        "owner": owner,
        "branch": branch,
        "base": f"{INTEGRATION_REF} at {base}",
        "created": today().isoformat(),
        "expires": expires.isoformat(),
    }
    owner_file = "".join(f"{key} = {toml_string(value)}\n" for key, value in fields.items())
    (root / f"{package}.owner.toml").write_text(owner_file, encoding="utf-8")
    print(f"Made {tree} on {branch} from {INTEGRATION_REF} at {base}; nothing installed.")  # noqa: T201
    # Owner notes and logs written into a tree stopped every retire of batch 3 (30 Oct).
    print(  # noqa: T201
        f"Its owner file is {package}.owner.toml beside it. Notes, scratch and logs go in"
        f" {package}.scratch or {package}.logs beside it, which retire moves along; a file of"
        " yours left inside the tree, ignored or not, stops its retire."
    )
