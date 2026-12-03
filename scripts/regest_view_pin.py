"""The shared regest view's pin (M4 P7): HisQu/fco-viewer's `dmw-view/src` at one commit, kept in
`frontend/src/vendor/regest-view/` exactly as that commit has it.

    python scripts/regest_view_pin.py pin <commit> [--repository <URL or path>]
    python scripts/regest_view_pin.py check

`pin` fetches the commit (from `--repository`, a URL or a local clone, to try a branch before it
is pushed; by default the pinned repository), checks that the fetched files hash to the commit's
own tree, and only then replaces the vendored folder and records the repository, the commit, the
folder's Git tree ID and each file's blob ID in `frontend/src/vendor/regest-view.pin.toml`. The
recorded repository stays the view's own, wherever the files were fetched from. It refuses to
replace a folder someone edited by hand, and names the files. A pin move is one commit whose
diff is the view's own change, reviewed as any change to DMW.

`check` needs neither network nor a Git repository (the gate runs it on an archive): it hashes the
vendored folder's files as Git does (text files with LF endings) and fails unless the tree ID is
the recorded one, naming each changed, added or missing file, so a hand edit fails the gate
(change the view in its repository, then pin it). Bare Python and Git.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDORED = Path("frontend/src/vendor/regest-view")
PIN = Path("frontend/src/vendor/regest-view.pin.toml")
PACKAGE_SOURCE = "dmw-view/src"
DEFAULT_REPOSITORY = "https://github.com/HisQu/fco-viewer.git"
FETCH_SECONDS = 300
TEXT_PROBE_BYTES = 8000


@dataclass(frozen=True)
class Pin:
    repository: str
    commit: str
    tree: str
    files: dict[str, str]


def git(*arguments: str, cwd: Path) -> str:
    return subprocess.run(  # noqa: S603 - git with this script's own arguments
        ["git", *arguments],  # noqa: S607 - git from PATH, as every DMW script runs it
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
        timeout=FETCH_SECONDS,
    ).stdout.strip()


def blob_id(content: bytes) -> str:
    """A file's Git blob ID as Git stores it: a text file (no NUL byte in its first 8000 bytes, as
    Git judges) with LF line endings, whatever the checkout wrote."""
    if b"\0" not in content[:TEXT_PROBE_BYTES]:
        content = content.replace(b"\r\n", b"\n")
    return hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()


def blob_ids(folder: Path) -> dict[str, str]:
    """Each file under `folder` by its path relative to it, with its blob ID."""
    return {
        path.relative_to(folder).as_posix(): blob_id(path.read_bytes())
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def tree_id(files: dict[str, str]) -> str:
    """The Git tree ID of these files (path to blob ID, every file mode 100644), as `git write-tree`
    gives for the same files."""
    blobs: dict[str, str] = {}
    nested: dict[str, dict[str, str]] = {}
    for path, blob in files.items():
        head, _, rest = path.partition("/")
        if rest:
            nested.setdefault(head, {})[rest] = blob
        else:
            blobs[head] = blob
    entries = {name: b"100644 " + name.encode() + b"\0" + bytes.fromhex(blob) for name, blob in blobs.items()}
    entries |= {name + "/": b"40000 " + name.encode() + b"\0" + bytes.fromhex(tree_id(folder)) for name, folder in nested.items()}
    # Git orders a tree's entries by name, a folder's name as if it ended in "/".
    body = b"".join(entries[key] for key in sorted(entries))
    return hashlib.sha1(b"tree %d\0" % len(body) + body, usedforsecurity=False).hexdigest()


def read_pin(root: Path) -> Pin:
    with (root / PIN).open("rb") as file:
        pin = tomllib.load(file)
    return Pin(str(pin["repository"]), str(pin["commit"]), str(pin["tree"]), dict(pin.get("files", {})))


def write_pin(root: Path, pin: Pin) -> None:
    # JSON's string escapes are TOML basic strings', so any path or URL reads back as written.
    lines = [
        "# The shared regest view's pin (scripts/regest_view_pin.py): never edit the vendored folder by hand.",
        f"repository = {json.dumps(pin.repository)}",
        f"commit = {json.dumps(pin.commit)}",
        f"tree = {json.dumps(pin.tree)}",
        "",
        "[files]",
        *(f"{json.dumps(path)} = {json.dumps(blob)}" for path, blob in sorted(pin.files.items())),
    ]
    (root / PIN).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def changed(found: dict[str, str], pinned: dict[str, str]) -> list[str]:
    """Each file that differs: `changed`, `added` or `missing`, by path."""
    return [
        f"{'missing' if path not in found else 'added' if path not in pinned else 'changed'}: {path}"
        for path in sorted(found.keys() | pinned.keys())
        if found.get(path) != pinned.get(path)
    ]


def check(root: Path = ROOT) -> int:
    if not (root / PIN).exists():
        sys.stderr.write(f"{PIN.as_posix()} is missing: pin the view first (just regest-view pin <commit>).\n")
        return 1
    pin = read_pin(root)
    found = blob_ids(root / VENDORED)
    if tree_id(found) != pin.tree:
        sys.stderr.write(
            f"{VENDORED.as_posix()} differs from {pin.repository} at {pin.commit}:\n"
            + "".join(f"  {line}\n" for line in changed(found, pin.files) or ["(the recorded file list itself)"])
            + "Change the view in its repository, then move the pin: just regest-view pin <commit>\n"
        )
        return 1
    print(f"{VENDORED.as_posix()} is {pin.repository} at {pin.commit[:12]}.")
    return 0


def hand_edits(folder: Path, current: Pin | None) -> list[str]:
    """What in `folder` its pin does not account for: every file of a folder that has no pin at all."""
    if not folder.exists():
        return []
    found = blob_ids(folder)
    if current is None:
        return [f"no pin: {path}" for path in found]
    if tree_id(found) == current.tree:
        return []
    return changed(found, current.files) or ["(a pin without its file list)"]


def refuse(edits: list[str]) -> int:
    sys.stderr.write(
        f"{VENDORED.as_posix()} holds files its pin does not account for; nothing was replaced. Move these changes "
        "to the view's repository first, or restore them from Git:\n" + "".join(f"  {line}\n" for line in edits)
    )
    return 1


def pin(commit: str, fetch_from: str | None, root: Path = ROOT) -> int:
    target = root / VENDORED
    current = read_pin(root) if (root / PIN).exists() else None
    if edits := hand_edits(target, current):
        return refuse(edits)
    repository = current.repository if current is not None else DEFAULT_REPOSITORY
    source = fetch_from or repository
    with tempfile.TemporaryDirectory(prefix="dmw-regest-view-") as private:
        fetched = Path(private) / "fetched"
        git("init", "--quiet", str(fetched), cwd=Path(private))
        git("fetch", "--quiet", "--depth", "1", source, commit, cwd=fetched)
        full = git("rev-parse", "FETCH_HEAD", cwd=fetched)
        tree = git("rev-parse", f"FETCH_HEAD:{PACKAGE_SOURCE}", cwd=fetched)
        git("checkout", "--quiet", "FETCH_HEAD", "--", PACKAGE_SOURCE, cwd=fetched)
        staged = fetched / PACKAGE_SOURCE
        files = blob_ids(staged)
        if tree_id(files) != tree:
            sys.stderr.write(
                f"{source} at {full[:12]}: {PACKAGE_SOURCE} does not hash to its own tree (a file stored with CRLF, "
                "executable or linked?); nothing was replaced.\n"
            )
            return 1
        kept = Path(private) / "kept"
        if target.exists():
            shutil.move(str(target), kept)
            # Checked again once moved aside: a file saved there while the commit was fetched is kept, not replaced.
            if edits := hand_edits(kept, current):
                shutil.move(str(kept), target)
                return refuse(edits)
        try:
            shutil.copytree(staged, target)
            write_pin(root, Pin(repository, full, tree, files))
            if check(root) != 0:
                raise RuntimeError
        except BaseException:
            shutil.rmtree(target, ignore_errors=True)
            if kept.exists():
                shutil.move(str(kept), target)
            if current is not None:
                write_pin(root, current)
            raise
    origin = "" if source == repository else f" (fetched from {source})"
    print(f"Pinned {VENDORED.as_posix()} to {repository} at {full[:12]}{origin}.")
    return 0


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    pinning = commands.add_parser("pin", help="vendor the view at a commit of its repository")
    pinning.add_argument("commit", help="a commit, or a branch of --repository")
    pinning.add_argument(
        "--repository", help="where to fetch it from, such as a local clone; the pin keeps naming the view's repository"
    )
    commands.add_parser("check", help="fail unless the vendored folder is the pinned commit's")
    parsed = parser.parse_args(arguments)
    return pin(parsed.commit, parsed.repository) if parsed.command == "pin" else check()


if __name__ == "__main__":
    sys.exit(main())
