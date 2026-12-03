"""The shared regest view's pin (M4 P7): HisQu/fco-viewer's `dmw-view/src` at one commit, kept in
`frontend/src/vendor/regest-view/` exactly as that commit has it.

    python scripts/regest_view_pin.py pin <commit> [--repository <URL or path>]
    python scripts/regest_view_pin.py check

`pin` fetches the commit, writes its `dmw-view/src` over the vendored folder and records the
repository, the commit and that folder's Git tree ID in `frontend/src/vendor/regest-view.pin.toml`.
A pin move is one commit whose diff is the view's own change, reviewed as any change to DMW.
`check` needs no network: it fails unless the vendored folder, as it stands in the working tree,
has the recorded tree ID, so a hand edit there fails the gate (change the view in its repository,
then pin it). Bare Python and Git.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDORED = Path("frontend/src/vendor/regest-view")
PIN = Path("frontend/src/vendor/regest-view.pin.toml")
PACKAGE_SOURCE = "dmw-view/src"
DEFAULT_REPOSITORY = "https://github.com/HisQu/fco-viewer.git"
FETCH_SECONDS = 300


def _git(*arguments: str, cwd: Path = ROOT, environment: dict[str, str] | None = None) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=cwd, env=environment, check=True, capture_output=True, text=True, timeout=FETCH_SECONDS
    ).stdout.strip()


def tree_id(folder: Path) -> str:
    """The Git tree ID of `folder` (relative to the repository) as its working tree has it, untracked files included,
    by a private index: the ID the same files have in any repository."""
    with tempfile.TemporaryDirectory(prefix="dmw-regest-view-") as private:
        environment = {**os.environ, "GIT_INDEX_FILE": str(Path(private) / "index")}
        _git("add", "--all", "--force", "--", folder.as_posix(), environment=environment)
        return _git("write-tree", f"--prefix={folder.as_posix()}/", environment=environment)


def read_pin() -> dict[str, str]:
    with (ROOT / PIN).open("rb") as file:
        pin = tomllib.load(file)
    return {key: str(pin[key]) for key in ("repository", "commit", "tree")}


def check() -> int:
    if not (ROOT / PIN).exists():
        sys.stderr.write(f"{PIN.as_posix()} is missing: pin the view first (python scripts/regest_view_pin.py pin <commit>).\n")
        return 1
    pin = read_pin()
    found = tree_id(VENDORED)
    if found != pin["tree"]:
        sys.stderr.write(
            f"{VENDORED.as_posix()} differs from {pin['repository']} at {pin['commit']} (tree {found}, pinned {pin['tree']}).\n"
            "Change the view in its repository, then move the pin: python scripts/regest_view_pin.py pin <commit>\n"
        )
        return 1
    print(f"{VENDORED.as_posix()} is {pin['repository']} at {pin['commit'][:12]}.")
    return 0


def pin(commit: str, repository: str) -> int:
    with tempfile.TemporaryDirectory(prefix="dmw-regest-view-") as private:
        fetched = Path(private) / "fetched"
        _git("init", "--quiet", str(fetched))
        _git("fetch", "--quiet", "--depth", "1", repository, commit, cwd=fetched)
        full = _git("rev-parse", "FETCH_HEAD", cwd=fetched)
        tree = _git("rev-parse", f"FETCH_HEAD:{PACKAGE_SOURCE}", cwd=fetched)
        _git("checkout", "--quiet", "FETCH_HEAD", "--", PACKAGE_SOURCE, cwd=fetched)
        target = ROOT / VENDORED
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(fetched / PACKAGE_SOURCE, target)
    (ROOT / PIN).write_text(
        "# The shared regest view's pin (scripts/regest_view_pin.py): never edit the vendored folder by hand.\n"
        f'repository = "{repository}"\ncommit = "{full}"\ntree = "{tree}"\n',
        encoding="utf-8",
        newline="\n",
    )
    print(f"Pinned {VENDORED.as_posix()} to {repository} at {full[:12]}.")
    return check()


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    pinning = commands.add_parser("pin", help="vendor the view at a commit of its repository")
    pinning.add_argument("commit")
    pinning.add_argument("--repository", default=DEFAULT_REPOSITORY)
    commands.add_parser("check", help="fail unless the vendored folder is the pinned commit's")
    parsed = parser.parse_args(arguments)
    return pin(parsed.commit, parsed.repository) if parsed.command == "pin" else check()


if __name__ == "__main__":
    sys.exit(main())
