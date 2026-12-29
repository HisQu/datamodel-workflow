"""Retention of what a deploy leaves on a server (scripts/deploy_retention.py and
deploy_retention_run.py, `deploy_setup.py retain`, docs/deploy.md D-9): which backups, code
folders and archives stay for given settings and dates; that the running, the rollback and the
command's own code folder always stay and that without a recorded rollback no code folder goes;
that nothing outside the deploy's names and folders is touched; that the default and a dry run
remove nothing; that only the approved list is removed, under the installation's lock."""

from __future__ import annotations

import gzip
import importlib
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable

deploy_setup: Final = importlib.import_module("deploy_setup")
retention_run: Final = importlib.import_module("deploy_retention_run")
deploy_installation: Final = importlib.import_module("deploy_installation")
deploy_retention: Final = importlib.import_module("deploy_retention")

BACKUP_FILES: Final = ("mongo.archive.gz", "server-data.tar.gz")
ARCHIVE_BYTES: Final = gzip.compress(b"x" * 1000)


def _installation(root: Path, settings: str | None = None) -> Path:
    directory = root / "deploy"
    (directory / "backups").mkdir(parents=True)
    (directory / "deploy.env").write_text(
        f"DEPLOY_NAME=dmw\nDEPLOY_DIRECTORY={directory.resolve().as_posix()}\n", encoding="utf-8"
    )
    if settings is not None:
        (directory / "retention.toml").write_text(settings, encoding="utf-8")
    return directory


def _backup(directory: Path, name: str, files: dict[str, bytes] | None = None) -> Path:
    folder = directory / "backups" / name
    folder.mkdir()
    for file, content in (files or dict.fromkeys(BACKUP_FILES, ARCHIVE_BYTES)).items():
        (folder / file).write_bytes(content)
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


def _approved(directory: Path) -> str:
    """Dry run, then the digest a person approves after reading it."""
    assert _retain(directory) == 0
    return (directory / "retention-dry-run.txt").read_text(encoding="utf-8").splitlines()[0]


def _retain_approved(directory: Path) -> int:
    return _retain(directory, "--yes", "--approved", _approved(directory))


def _names(folder: Path) -> set[str]:
    return {path.name for path in folder.iterdir()}


def test_without_settings_everything_stays_even_with_yes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = _installation(tmp_path)
    names = {"20261001T000000Z", "20261101T000000Z", "20261201T000000Z"}
    for name in names:
        _backup(directory, name)

    assert _retain(directory, "--yes") == 0

    assert _names(directory / "backups") == names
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
    _backup(directory, "20261216T090000Z", {"mongo.archive.gz": ARCHIVE_BYTES})  # incomplete
    _backup(
        directory,
        "20261217T090000Z",
        {"mongo.archive.gz": ARCHIVE_BYTES, "server-data.tar.gz": b""},
    )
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
    "20261217T090000Z",
    "copied-by-hand",
    "notes.txt",
}


def test_backups_keep_the_newest_the_first_of_each_month_named_and_incomplete(
    tmp_path: Path,
) -> None:
    directory = _installation(tmp_path, BACKUP_SETTINGS)
    _backups_of_three_months(directory)

    assert _retain_approved(directory) == 0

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
    assert "In all 3 go:" in output
    assert f"({3 * 2 * len(ARCHIVE_BYTES):,} bytes)" in output
    assert f"(mongo.archive.gz {len(ARCHIVE_BYTES)} bytes, server-data.tar.gz missing)" in output
    assert "Dry run: nothing removed" in output


def test_a_backup_kept_by_the_rule_but_not_restorable_stays_and_the_next_one_counts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = _installation(tmp_path, "[backups]\nkeep_newest = 1\n")
    _backup(directory, "20261201T000000Z")
    _backup(directory, "20261202T000000Z")
    _backup(directory, "20261203T000000Z", dict.fromkeys(BACKUP_FILES, ARCHIVE_BYTES[:-8]))

    assert _retain(directory, "--verify") == 0
    approved = (directory / "retention-dry-run.txt").read_text(encoding="utf-8").split()[0]
    assert _retain(directory, "--yes", "--verify", "--approved", approved) == 0

    assert _names(directory / "backups") == {"20261202T000000Z", "20261203T000000Z"}
    assert "kept, not restorable" in capsys.readouterr().out


def test_without_a_recorded_rollback_no_code_folder_goes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = tmp_path / "dmw-v2"
    directory = _installation(base, _code_settings(base, 1))
    running = _code_folder(base, "aaaaaaa", 5)
    for commit, day in (("bbbbbbb", 1), ("ccccccc", 2)):
        _code_folder(base, commit, day)
    (base / "code").symlink_to(running, target_is_directory=True)

    assert _retain(directory, "--yes") == 0

    assert {"code-aaaaaaa", "code-bbbbbbb", "code-ccccccc"} <= _names(base)
    assert "no code.previous link" in capsys.readouterr().out


def _code_settings(base: Path, keep: int) -> str:
    return (
        f'unattended = true\n[code]\nfolder = "{base.resolve().as_posix()}"\nkeep_newest = {keep}\n'
    )


def _code_world(base: Path) -> Path:
    """Code folders a (running, oldest), b (the rollback), c, d, e (newest) and a folder an
    unpack left; the installation keeps the newest one besides those it protects."""
    directory = _installation(base, _code_settings(base, 1))
    running = _code_folder(base, "aaaaaaa", 1)
    previous = _code_folder(base, "bbbbbbb", 2)
    for commit, day in (("ccccccc", 3), ("ddddddd", 4), ("eeeeeee", 5)):
        _code_folder(base, commit, day)
    (base / "code").symlink_to(Path(running.name), target_is_directory=True)  # relative
    (base / "code.previous").symlink_to(previous, target_is_directory=True)
    (base / "code-fffffff.unpacking").mkdir()
    return directory


def test_the_running_and_the_rollback_code_folder_stay_whatever_their_age(tmp_path: Path) -> None:
    base = tmp_path / "dmw-v2"
    directory = _code_world(base)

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


def test_the_code_folder_the_command_runs_from_stays(tmp_path: Path) -> None:
    base = tmp_path / "dmw-v2"
    directory = _code_world(base)
    installation = deploy_installation.Installation(directory.resolve())

    code = retention_run.retain(
        installation, base / "code-ccccccc", remove=True, approved=None, verify=False, say=print
    )

    assert code == 0
    assert "code-ccccccc" in _names(base)
    assert "code-ddddddd" not in _names(base)


def test_a_deploy_that_moves_code_during_removal_stops_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = tmp_path / "dmw-v2"
    directory = _code_world(base)
    installation = deploy_installation.Installation(directory.resolve())
    settings = deploy_retention.read_settings(installation).kinds[deploy_retention.Kind.CODE]
    own_tree = tmp_path.resolve() / "elsewhere"
    survey = retention_run.survey(deploy_retention.Kind.CODE, settings, own_tree, verify=False)
    going = [(path, survey) for path, why in survey.verdicts.items() if not why]
    (base / "code").unlink()
    (base / "code").symlink_to(base / "code-ccccccc", target_is_directory=True)  # a rollback deploy

    assert (
        retention_run.remove_listed(sorted(going, key=lambda item: item[0]), own_tree, print) == 1
    )

    assert "code-ccccccc" in _names(base)
    assert "STOPPED before" in capsys.readouterr().out


@pytest.mark.parametrize(
    "point",
    [
        lambda base: base / "code-0000000",  # dangling
        lambda base: base.parent,  # outside the folder
    ],
    ids=["dangling", "outside"],
)
def test_code_retention_refuses_when_code_names_no_code_folder_beside_it(
    tmp_path: Path, point: Callable[[Path], Path]
) -> None:
    base = tmp_path / "dmw-v2"
    directory = _installation(base, _code_settings(base, 1))
    for commit, day in (("aaaaaaa", 1), ("bbbbbbb", 2), ("ccccccc", 3)):
        _code_folder(base, commit, day)
    (base / "code").symlink_to(point(base), target_is_directory=True)

    assert _retain(directory, "--yes") == 2

    assert {"code-aaaaaaa", "code-bbbbbbb", "code-ccccccc"} <= _names(base)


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

    assert _retain_approved(directory) == 0

    assert _names(switch) == {
        "dmw-2222222.tar.gz",
        "dmw-3333333.tar.gz",
        "update-v2.sh",
        "dmw-4444444.tar.gz.partial",
    }


def test_links_and_names_that_are_not_real_times_are_left_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    for file in BACKUP_FILES:
        (outside / file).write_bytes(ARCHIVE_BYTES)
    directory = _installation(tmp_path, "[backups]\nkeep_newest = 1\n")
    _backup(directory, "20261201T000000Z")
    _backup(directory, "20261202T000000Z")
    _backup(directory, "20261332T000000Z")  # month 13: not a real time
    (directory / "backups" / "20261101T000000Z").symlink_to(outside, target_is_directory=True)

    assert _retain_approved(directory) == 0

    assert _names(directory / "backups") == {
        "20261202T000000Z",
        "20261332T000000Z",
        "20261101T000000Z",
    }
    assert _names(outside) == set(BACKUP_FILES)
    assert "not a real time" in capsys.readouterr().out


def test_only_the_approved_list_is_removed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = _installation(tmp_path, "[backups]\nkeep_newest = 1\n")
    _backup(directory, "20261201T000000Z")
    _backup(directory, "20261202T000000Z")
    approved = _approved(directory)
    _backup(directory, "20261203T000000Z")  # a deploy in between: 1202 goes now as well

    assert _retain(directory, "--yes") == 2
    assert _retain(directory, "--yes", "--approved", approved) == 2

    assert _names(directory / "backups") == {
        "20261201T000000Z",
        "20261202T000000Z",
        "20261203T000000Z",
    }
    assert "now goes, not approved" in capsys.readouterr().out


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="the server's lock is flock, which a second hold through the same file passes; "
    "Windows' byte lock refuses it, and no update runs there",
)
def test_retention_refuses_while_another_holds_the_installation_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = _installation(tmp_path, "unattended = true\n[backups]\nkeep_newest = 1\n")
    _backup(directory, "20261201T000000Z")
    _backup(directory, "20261202T000000Z")
    lock = importlib.import_module("file_lock")

    with (directory / "deploy.lock").open("a+b") as update:
        assert lock.locked(update, lock=True)
        assert _retain(directory, "--yes") == 2
        assert len(_names(directory / "backups")) == 2
        monkeypatch.setenv("DEPLOY_LOCK_FD", str(update.fileno()))  # the update hands it down
        assert _retain(directory, "--yes") == 0

    assert _names(directory / "backups") == {"20261202T000000Z"}


@pytest.mark.parametrize(
    ("settings", "breaks_the_installation"),
    [
        ("[backups]\nkeep_newest = 1\n", True),
        ("[backups]\nkeep_newest = 0\n", False),
        ("[backups]\nkeep_newest = -1\n", False),
        ('[backups]\nkeep_newest = "1"\n', False),
        ("[backups]\nkeep_newest = true\n", False),
        ("[backups]\nkeep_newset = 1\n", False),
        ('[backups]\nkeep_newest = 1\nkeep_named = ["20261029T060016"]\n', False),
        ("[code]\nkeep_newest = 1\n", False),
        ("[backups]\nkeep_newest = 1\nminimum_archive_bytes = -1\n", False),
    ],
    ids=[
        "another installation",
        "keep none",
        "negative",
        "string",
        "bool",
        "misspelt key",
        "named not found",
        "code without folder",
        "negative minimum",
    ],
)
def test_a_refusal_removes_nothing(
    tmp_path: Path, settings: str, *, breaks_the_installation: bool
) -> None:
    directory = _installation(tmp_path, "unattended = true\n" + settings)
    _backup(directory, "20261201T000000Z")
    _backup(directory, "20261202T000000Z")
    if breaks_the_installation:
        (directory / "deploy.env").write_text(
            f"DEPLOY_DIRECTORY={(tmp_path / 'other').as_posix()}\n", encoding="utf-8"
        )

    assert _retain(directory, "--yes") == 2

    assert _names(directory / "backups") == {"20261201T000000Z", "20261202T000000Z"}


def test_a_hollow_backup_the_rule_would_keep_stays_as_not_restorable_and_does_not_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = _installation(tmp_path, "[backups]\nkeep_newest = 1\nminimum_archive_bytes = 200\n")
    real = gzip.compress(os.urandom(400))
    hollow = gzip.compress(b"")  # a valid gzip of nothing: passes a gzip test
    _backup(directory, "20261201T000000Z", dict.fromkeys(BACKUP_FILES, real))
    _backup(directory, "20261202T000000Z", dict.fromkeys(BACKUP_FILES, real))
    _backup(directory, "20261203T000000Z", {"mongo.archive.gz": real, "server-data.tar.gz": hollow})

    assert _retain_approved(directory) == 0

    assert _names(directory / "backups") == {"20261202T000000Z", "20261203T000000Z"}
    output = capsys.readouterr().out
    assert f"kept, not restorable  (mongo.archive.gz {len(real)} bytes, " in output
    assert f"server-data.tar.gz {len(hollow)} bytes)" in output


def test_yes_without_approval_refuses_in_one_line_before_listing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    directory = _installation(tmp_path, "[backups]\nkeep_newest = 1\n")
    _backup(directory, "20261201T000000Z")
    _backup(directory, "20261202T000000Z")

    assert _retain(directory, "--yes") == 2

    assert capsys.readouterr().out.strip().count("\n") == 0
    assert len(_names(directory / "backups")) == 2
