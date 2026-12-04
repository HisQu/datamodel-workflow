"""Spec: M4 P7 (Johannes, 3 Dec 10:20: "pinned and daniel can change things in his repo and it
reaches the DMW"): the shared regest view is vendored at one commit; `check` fails on any hand
edit, offline and without a Git repository (the gate runs it on an archive); `pin` keeps the
view's repository as the pin's identity wherever it fetched from, and replaces only what Git
holds."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

from tests.setup.gate_support import REPOSITORY

SCRIPT: Final = REPOSITORY / "scripts" / "regest_view_pin.py"
FILES: Final = {
    "index.ts": b'export { View } from "./view/View";\r\n',
    "view/View.tsx": b"export const View = () => null;\n",
    "view/b-c.ts": b"export const near = 1;\n",
    "view.ts": b"export {};\n",
    "picture.bin": b"\x89PNG\r\n\0\r\n",
}


@pytest.fixture(scope="module")
def pinning() -> ModuleType:
    spec = importlib.util.spec_from_file_location("regest_view_pin", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("regest_view_pin", module)
    spec.loader.exec_module(module)
    return module


def git(checkout: Path, *arguments: str) -> str:
    return subprocess.run(  # noqa: S603
        ["git", *arguments],  # noqa: S607
        cwd=checkout,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _write(folder: Path, files: dict[str, bytes]) -> None:
    for name, content in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(content)


@pytest.fixture(scope="module")
def clone(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A fictional clone of the view's repository, in a folder whose name has a space; one per
    module, as a commit runs the machine's hooks."""
    clone = tmp_path_factory.mktemp("review repo") / "fco viewer"
    clone.mkdir()
    git(clone, "init", "--quiet", "--initial-branch", "main")
    git(clone, "config", "user.email", "builder@example.invalid")
    git(clone, "config", "user.name", "Fictional Builder")
    git(clone, "config", "core.autocrlf", "false")
    _write(
        clone / "dmw-view" / "src",
        {name: content.replace(b"\r\n", b"\n") for name, content in FILES.items()},
    )
    _write(clone / "dmw-view" / "src", {"picture.bin": FILES["picture.bin"]})
    git(clone, "add", "--all")
    git(clone, "commit", "--quiet", "-m", "fictional view")
    return clone


def _checkout(pinning: ModuleType, root: Path) -> Path:
    """A fresh DMW checkout with nothing pinned yet."""
    dmw = root / "dmw"
    (dmw / pinning.PIN).parent.mkdir(parents=True)
    git(dmw, "init", "--quiet")
    return dmw


@pytest.fixture(scope="module")
def committed(pinning: ModuleType, clone: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A DMW checkout whose pin and vendored folder are committed; one per module, as a commit
    runs the machine's hooks. Tests work on a copy of it."""
    dmw = _checkout(pinning, tmp_path_factory.mktemp("committed"))
    git(dmw, "config", "user.email", "builder@example.invalid")
    git(dmw, "config", "user.name", "Fictional Builder")
    assert pinning.pin("main", str(clone), root=dmw) == 0
    git(dmw, "add", "--all")
    git(dmw, "commit", "--quiet", "-m", "pin the fictional view")
    return dmw


def _copy(committed: Path, root: Path) -> Path:
    return Path(shutil.copytree(committed, root / "dmw"))


def test_the_tree_is_the_one_git_writes_whatever_the_line_endings(
    pinning: ModuleType, clone: Path, tmp_path: Path
) -> None:
    expected = git(clone, "rev-parse", "HEAD:dmw-view/src")
    # The same files as a Windows checkout writes them (CRLF text, binary untouched).
    checkout = tmp_path / "checkout"
    _write(checkout, FILES)
    assert pinning.tree_id(pinning.blob_ids(checkout)) == expected


def test_pin_from_a_local_clone_keeps_the_views_repository_and_check_passes_without_git(
    pinning: ModuleType, clone: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dmw = _checkout(pinning, tmp_path)
    assert pinning.pin("main", str(clone), root=dmw) == 0
    assert "fetched from" in capsys.readouterr().out
    with (dmw / pinning.PIN).open("rb") as file:
        recorded = tomllib.load(file)
    assert recorded["repository"] == pinning.DEFAULT_REPOSITORY
    assert recorded["commit"] == git(clone, "rev-parse", "HEAD")
    assert recorded["tree"] == git(clone, "rev-parse", "HEAD:dmw-view/src")
    assert sorted(recorded["files"]) == sorted(FILES)
    # The gate checks an archive: no Git repository at all.
    shutil.rmtree(dmw / ".git")
    assert pinning.check(root=dmw) == 0


def test_check_names_every_hand_edit(
    pinning: ModuleType, committed: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dmw = _copy(committed, tmp_path)
    vendored = dmw / pinning.VENDORED
    (vendored / "view" / "View.tsx").write_bytes(b"export const View = () => 1;\n")
    (vendored / "view" / "Extra.tsx").write_bytes(b"export {};\n")
    (vendored / "view.ts").unlink()
    capsys.readouterr()
    assert pinning.check(root=dmw) == 1
    report = capsys.readouterr().err
    assert "changed: view/View.tsx" in report
    assert "added: view/Extra.tsx" in report
    assert "missing: view.ts" in report


def test_pin_never_replaces_a_hand_edit(
    pinning: ModuleType,
    clone: Path,
    committed: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    dmw = _copy(committed, tmp_path)
    edited = dmw / pinning.VENDORED / "view" / "View.tsx"
    edited.write_bytes(b"export const View = () => 1;\n")
    pinned = (dmw / pinning.PIN).read_bytes()
    assert pinning.pin("main", str(clone), root=dmw) == 1
    assert "view/View.tsx" in capsys.readouterr().err
    assert edited.read_bytes() == b"export const View = () => 1;\n"
    assert (dmw / pinning.PIN).read_bytes() == pinned


def test_pin_keeps_a_file_saved_while_it_fetched(
    pinning: ModuleType,
    clone: Path,
    committed: Path,
    tmp_path: Path,
    *,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Spec: Sol fix check 1, R3: a file saved in the vendored folder while the commit is fetched
    # is not lost; the pin refuses and names it.
    dmw = _copy(committed, tmp_path)
    pinned = (dmw / pinning.PIN).read_bytes()
    saved = dmw / pinning.VENDORED / "view" / "Saved.tsx"
    fetch = pinning.git

    def saving_while_fetching(*arguments: str, cwd: Path) -> str:
        if arguments[0] == "checkout":
            saved.write_bytes(b"export {};\n")
        return str(fetch(*arguments, cwd=cwd))

    monkeypatch.setattr(pinning, "git", saving_while_fetching)
    assert pinning.pin("main", str(clone), root=dmw) == 1
    assert "view/Saved.tsx" in capsys.readouterr().err
    assert saved.read_bytes() == b"export {};\n"
    assert (dmw / pinning.PIN).read_bytes() == pinned


def test_pin_refuses_a_folder_without_a_pin(
    pinning: ModuleType, clone: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dmw = _checkout(pinning, tmp_path)
    stray = dmw / pinning.VENDORED / "Stray.tsx"
    stray.parent.mkdir(parents=True)
    stray.write_bytes(b"export {};\n")
    assert pinning.pin("main", str(clone), root=dmw) == 1
    assert "Stray.tsx" in capsys.readouterr().err
    assert stray.exists()
    assert not (dmw / pinning.PIN).exists()


@pytest.mark.parametrize("failing", ["rmtree", "copytree"])
def test_a_pin_that_fails_halfway_loses_nothing_git_does_not_hold(
    pinning: ModuleType,
    clone: Path,
    committed: Path,
    tmp_path: Path,
    *,
    monkeypatch: pytest.MonkeyPatch,
    failing: str,
) -> None:
    # Spec: Sol fix check 2, R8: a failure in the middle of the replacement (a locked file, say)
    # must not lose the vendored folder, whichever step it hits: after the old folder is gone, or
    # before the new one is whole. The pin replaces only what Git holds, so Git brings it back.
    dmw = _copy(committed, tmp_path)
    before = pinning.blob_ids(dmw / pinning.VENDORED)
    pinned = (dmw / pinning.PIN).read_bytes()
    step = getattr(shutil, failing)

    def failing_step(*arguments: object, **options: object) -> None:
        if failing == "rmtree":
            step(*arguments, **options)
        raise PermissionError(13, "locked")

    monkeypatch.setattr(pinning.shutil, failing, failing_step)
    with pytest.raises(PermissionError):
        pinning.pin("main", str(clone), root=dmw)
    monkeypatch.undo()
    git(dmw, "restore", "--", ".")
    assert pinning.blob_ids(dmw / pinning.VENDORED) == before
    assert (dmw / pinning.PIN).read_bytes() == pinned
    assert git(dmw, "status", "--porcelain") == ""


def test_check_without_a_pin_says_so(
    pinning: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert pinning.check(root=_checkout(pinning, tmp_path)) == 1
    assert "is missing" in capsys.readouterr().err
