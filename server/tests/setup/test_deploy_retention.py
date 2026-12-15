"""Retention of what a deploy leaves on a server (scripts/deploy_retention.py, `deploy_setup.py
retain`, docs/deploy.md D-9): which backups, code folders and archives stay for given settings
and dates, that the running and the rollback code folder always stay, that nothing outside the
deploy's names and folders is touched, and that the default and a dry run remove nothing."""

from __future__ import annotations

import importlib
import os
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from pathlib import Path

deploy_setup: Final = importlib.import_module("deploy_setup")

COMPLETE: Final = ("mongo.archive.gz", "server-data.tar.gz")


def _installation(root: Path, settings: str | None = None) -> Path:
    directory = root / "deploy"
    (directory / "backups").mkdir(parents=True)
    (directory / "deploy.env").write_text(
        f"DEPLOY_NAME=dmw\nDEPLOY_DIRECTORY={directory.resolve().as_posix()}\n", encoding="utf-8"
    )
    if settings is not None:
        (directory / "retention.toml").write_text(settings, encoding="utf-8")
    return directory


def _backup(directory: Path, name: str, files: tuple[str, ...] = COMPLETE) -> Path:
    folder = directory / "backups" / name
    folder.mkdir()
    for file in files:
        (folder / file).write_bytes(b"x" * 1000)
    return folder


def _made(path: Path, day: int) -> Path:
    stamp = datetime(2026, 12, day, tzinfo=UTC).timestamp()
    os.utime(path, (stamp, stamp))
    return path


def _code_folder(base: Path, commit: str, day: int) -> Path:
    folder = base / f"code-{commit}"
    (folder / "scripts").mkdir(parents=True)
    (folder / "scripts" / "deploy_setup.py").write_text("# code\n", encoding="utf-8")
    return _made(folder, day)


def _retain(directory: Path, *options: str) -> int:
    code: int = deploy_setup.main(["--directory", str(directory), "retain", *options])
    return code


def _names(folder: Path) -> set[str]:
    return {path.name for path in folder.iterdir()}


def test_without_settings_everything_stays_even_with_yes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = _installation(tmp_path)
    for name in ("20261001T000000Z", "20261101T000000Z", "20261201T000000Z"):
        _backup(directory, name)

    assert _retain(directory, "--yes") == 0

    assert _names(directory / "backups") == {
        "20261001T000000Z",
        "20261101T000000Z",
        "20261201T000000Z",
    }
    assert "everything stays" in capsys.readouterr().out


BACKUP_SETTINGS: Final = """\
[backups]
keep_newest = 2
keep_first_of_month = true
keep_named = ["20261020T120000Z"]
"""


def _backups_of_three_months(directory: Path) -> None:
    for name in (
        "20261010T090000Z",  # first of October
        "20261020T120000Z",  # named: made by hand
        "20261025T090000Z",
        "20261102T090000Z",  # first of November
        "20261115T090000Z",
        "20261201T090000Z",  # first of December
        "20261210T090000Z",
        "20261214T090000Z",  # newest two
        "20261215T090000Z",
    ):
        _backup(directory, name)
    _backup(directory, "20261216T090000Z", files=("mongo.archive.gz",))  # incomplete
    (directory / "backups" / "copied-by-hand").mkdir()
    (directory / "backups" / "notes.txt").write_text("kept", encoding="utf-8")


BACKUPS_THAT_STAY: Final = {
    "20261010T090000Z",
    "20261020T120000Z",
    "20261102T090000Z",
    "20261201T090000Z",
    "20261214T090000Z",
    "20261215T090000Z",
    "20261216T090000Z",
    "copied-by-hand",
    "notes.txt",
}


def test_backups_keep_the_newest_the_first_of_each_month_named_and_incomplete(
    tmp_path: Path,
) -> None:
    directory = _installation(tmp_path, BACKUP_SETTINGS)
    _backups_of_three_months(directory)

    assert _retain(directory, "--yes") == 0

    assert _names(directory / "backups") == BACKUPS_THAT_STAY


def test_a_dry_run_lists_exactly_what_goes_and_removes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = _installation(tmp_path, BACKUP_SETTINGS)
    _backups_of_three_months(directory)
    before = _names(directory / "backups")

    assert _retain(directory) == 0

    assert _names(directory / "backups") == before
    output = capsys.readouterr().out
    going = {line.split()[1] for line in output.splitlines() if line.startswith("  goes ")}
    backups = (directory / "backups").resolve()
    assert going == {str(backups / name) for name in before - BACKUPS_THAT_STAY}
    assert "In all 3 go" in output
    assert "(6,000 bytes)" in output
    assert "Dry run: nothing was removed" in output


def test_the_running_and_the_rollback_code_folder_stay_whatever_their_age(tmp_path: Path) -> None:
    base = tmp_path / "dmw-v2"
    directory = _installation(
        base, f'[code]\nfolder = "{base.resolve().as_posix()}"\nkeep_newest = 1\n'
    )
    running = _code_folder(base, "aaaaaaa", 1)
    previous = _code_folder(base, "bbbbbbb", 2)
    for commit, day in (("ccccccc", 3), ("ddddddd", 4), ("eeeeeee", 5)):
        _code_folder(base, commit, day)
    (base / "code").symlink_to(running, target_is_directory=True)
    (base / "code.previous").symlink_to(previous, target_is_directory=True)
    (base / "code-fffffff.unpacking").mkdir()

    assert _retain(directory, "--yes") == 0

    assert _names(base) == {
        "deploy",
        "code",
        "code.previous",
        "code-aaaaaaa",
        "code-bbbbbbb",
        "code-eeeeeee",
        "code-fffffff.unpacking",
    }


def test_archives_keep_the_newest_and_leave_other_files_alone(tmp_path: Path) -> None:
    switch = tmp_path / "switch"
    switch.mkdir()
    directory = _installation(
        tmp_path, f'[archives]\nfolder = "{switch.resolve().as_posix()}"\nkeep_newest = 2\n'
    )
    for commit, day in (("1111111", 1), ("2222222", 2), ("3333333", 3)):
        archive = switch / f"dmw-{commit}.tar.gz"
        archive.write_bytes(b"x")
        _made(archive, day)
    (switch / "update-v2.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (switch / "dmw-4444444.tar.gz.partial").write_bytes(b"x")

    assert _retain(directory, "--yes") == 0

    assert _names(switch) == {
        "dmw-2222222.tar.gz",
        "dmw-3333333.tar.gz",
        "update-v2.sh",
        "dmw-4444444.tar.gz.partial",
    }


def test_a_link_with_a_backups_name_is_never_followed_or_removed(tmp_path: Path) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "mongo.archive.gz").write_bytes(b"keep")
    (outside / "server-data.tar.gz").write_bytes(b"keep")
    directory = _installation(tmp_path, "[backups]\nkeep_newest = 1\n")
    _backup(directory, "20261201T000000Z")
    _backup(directory, "20261202T000000Z")
    (directory / "backups" / "20261101T000000Z").symlink_to(outside, target_is_directory=True)

    assert _retain(directory, "--yes") == 0

    assert _names(directory / "backups") == {"20261202T000000Z", "20261101T000000Z"}
    assert _names(outside) == {"mongo.archive.gz", "server-data.tar.gz"}


@pytest.mark.parametrize(
    ("settings", "breaks_the_installation"),
    [
        ("[backups]\nkeep_newest = 1\n", True),
        ("[backups]\nkeep_newest = 0\n", False),
        ("[backups]\nkeep_newset = 1\n", False),
        ("[code]\nkeep_newest = 1\n", False),
    ],
    ids=["another installation", "keep none", "misspelt key", "code without folder"],
)
def test_a_refusal_removes_nothing(
    tmp_path: Path, settings: str, *, breaks_the_installation: bool
) -> None:
    directory = _installation(tmp_path, settings)
    _backup(directory, "20261201T000000Z")
    _backup(directory, "20261202T000000Z")
    if breaks_the_installation:
        (directory / "deploy.env").write_text(
            f"DEPLOY_DIRECTORY={(tmp_path / 'other').as_posix()}\n", encoding="utf-8"
        )

    assert _retain(directory, "--yes") == 2

    assert _names(directory / "backups") == {"20261201T000000Z", "20261202T000000Z"}


def test_code_retention_refuses_when_code_names_no_code_folder_beside_it(tmp_path: Path) -> None:
    base = tmp_path / "dmw-v2"
    directory = _installation(
        base, f'[code]\nfolder = "{base.resolve().as_posix()}"\nkeep_newest = 1\n'
    )
    for commit, day in (("aaaaaaa", 1), ("bbbbbbb", 2)):
        _code_folder(base, commit, day)

    assert _retain(directory, "--yes") == 2

    assert {"code-aaaaaaa", "code-bbbbbbb"} <= _names(base)
