"""The record of `just db-start` (scripts/local_settings.py): the first start records its
container in the installation's settings.env, later starts and stops use it, it is written
in one step and never half-read, and without Docker the installed MongoDB still works.
Docker is replaced by fakes (mongo_support.py)."""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from tests.setup.mongo_support import (
    DEFAULT_PORT,
    OTHER_PORT,
    FakeDocker,
    published,
    settings_record,
    settings_text,
)

if TYPE_CHECKING:
    from types import ModuleType


# ---------------------------------------------------------------- the record


def test_an_existing_installation_records_its_legacy_container_on_its_next_start(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    legacy = published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("exited", legacy)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, settings_record(tmp_path)) == 0
    assert mongo.stop_database(OTHER_PORT, settings_record(tmp_path)) == 0

    assert docker.calls == [("start", "dmw-mongo"), ("stop", "dmw-mongo")]
    assert settings_text(tmp_path) == (
        "LOCAL_MONGO_CONTAINER=dmw-mongo\n"
        "LOCAL_MONGO_VOLUME=dmw-mongo-data\n"
        "LOCAL_MONGO_CONTAINER_PORT=27141\n"
    )


def test_an_installation_keeps_its_container_when_another_one_is_removed(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Review of 9ac33f45: A uses the legacy `dmw-mongo` on 27141, so B on 27017 gets
    `dmw-mongo-27017`. Once A is removed, B kept resolving to `dmw-mongo` (A's old data or
    an empty database) and `db-stop` missed B's container."""
    installation_a, installation_b = tmp_path / "a", tmp_path / "b"
    legacy = published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("exited", legacy)})
    docker.install(mongo, monkeypatch)
    assert mongo.start_database(OTHER_PORT, settings_record(installation_a)) == 0

    assert mongo.start_database(DEFAULT_PORT, settings_record(installation_b)) == 0
    assert mongo.stop_database(DEFAULT_PORT, settings_record(installation_b)) == 0
    del docker.containers["dmw-mongo"]  # A is removed: `docker rm -f dmw-mongo`
    docker.calls.clear()

    assert mongo.start_database(DEFAULT_PORT, settings_record(installation_b)) == 0
    assert mongo.stop_database(DEFAULT_PORT, settings_record(installation_b)) == 0

    assert docker.calls == [("start", "dmw-mongo-27017"), ("stop", "dmw-mongo-27017")]
    assert "dmw-mongo" not in docker.containers, "nothing was created in A's place"


def test_recorded_names_survive_a_restart_and_win_over_inference(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """B records `dmw-mongo-27017` while `dmw-mongo` belongs to 27141. After that container
    is gone, inference alone would answer `dmw-mongo`; a new process keeps B's record."""
    legacy = published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("running", legacy)})
    docker.install(mongo, monkeypatch)
    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 0
    assert mongo.stop_database(DEFAULT_PORT, settings_record(tmp_path)) == 0
    del docker.containers["dmw-mongo"]

    for name in ("local_mongo", "local_settings"):
        sys.modules.pop(name, None)
    restarted = importlib.import_module("local_mongo")
    docker.install(restarted, monkeypatch)
    # B's container, as the reloaded module's classes describe it in a new process.
    own = restarted.PublishedPort(DEFAULT_PORT, "dmw-mongo-27017-data")
    docker.containers = {"dmw-mongo-27017": ("exited", own)}
    docker.calls.clear()

    assert restarted.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 0

    assert docker.calls == [("start", "dmw-mongo-27017")]


def test_another_port_infers_and_records_anew(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """After `configure-local` changes `mongo_port`, the old record names another port."""
    docker = FakeDocker(mongo, {})
    docker.install(mongo, monkeypatch)
    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 0

    assert mongo.start_database(OTHER_PORT, settings_record(tmp_path)) == 0

    assert docker.calls[-1][:4] == ("run", "--detach", "--name", "dmw-mongo-27141")
    assert "LOCAL_MONGO_CONTAINER=dmw-mongo-27141\n" in settings_text(tmp_path)


@pytest.mark.parametrize(
    "settings",
    [
        "LOCAL_MONGO_CONTAINER=dmw-mongo-27017\n",
        "LOCAL_MONGO_CONTAINER=dmw-mongo-27017\nLOCAL_MONGO_VOLUME=dmw-mongo-27017-data\n",
        "LOCAL_MONGO_CONTAINER=dmw-mongo-27017\nLOCAL_MONGO_VOLUME=\nLOCAL_MONGO_CONTAINER_PORT=27017\n",
        "LOCAL_MONGO_CONTAINER=x\nLOCAL_MONGO_VOLUME=y\nLOCAL_MONGO_CONTAINER_PORT=port\n",
    ],
)
def test_an_incomplete_or_malformed_record_is_an_error_not_absent(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, settings: str
) -> None:
    """Review of 91b5ea6a: part of a record counted as none, so inference started again."""
    (tmp_path / "settings.env").write_text(settings, encoding="utf-8")
    docker = FakeDocker(mongo, {})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 1
    assert mongo.stop_database(DEFAULT_PORT, settings_record(tmp_path)) == 1

    assert docker.calls == [], "nothing is created, started or stopped"
    assert all("incomplete or malformed MongoDB record" in said for said in docker.said)
    assert settings_text(tmp_path) == settings, "the record is left for the owner to repair"


def test_a_failed_record_write_leaves_the_old_file_whole(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Review of 91b5ea6a: the record was written in place, so a stop mid-write left part
    of it. The file is now replaced in one step, or not at all."""
    before = "LOCAL_MONGO_PORT=27017\n"
    (tmp_path / "settings.env").write_text(before, encoding="utf-8")

    def interrupted(_self: Path, _target: Path) -> None:
        message = "interrupted"
        raise OSError(message)

    monkeypatch.setattr(Path, "replace", interrupted)
    record = settings_record(tmp_path)
    container = mongo.MongoContainer("dmw-mongo-27017", "dmw-mongo-27017-data")

    with pytest.raises(OSError, match="interrupted"):
        record.record(container, DEFAULT_PORT)  # type: ignore[attr-defined]

    assert settings_text(tmp_path) == before
    assert sorted(path.name for path in tmp_path.iterdir()) == ["settings.env"], "no temp file"


# ---------------------------------------------------------------- without Docker


def test_a_healthy_native_mongodb_needs_no_running_docker(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Review of c886240d: with the installed MongoDB answering, nothing recorded, and
    Docker Desktop installed but stopped, `db-start` inspected Docker and exited 1. The
    installed service has no mongot, so this is light mode."""
    docker = FakeDocker(mongo, {})
    docker.answering.add(DEFAULT_PORT)
    docker.daemon_up = False
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path), light=True) == 0
    assert mongo.stop_database(DEFAULT_PORT, settings_record(tmp_path)) == 0

    assert docker.said[0] == "MongoDB already answers on 127.0.0.1:27017."
    assert docker.inspected == [], "Docker is not asked"
    assert docker.calls == []
    assert not (tmp_path / "settings.env").exists(), "nothing is recorded"


def test_a_recorded_container_is_not_trusted_while_docker_is_down(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """With a recorded Docker association, an answering port proves nothing: it may be
    another program. Start and stop refuse until Docker can check the container."""
    record = settings_record(tmp_path)
    record.record(mongo.MongoContainer("dmw-mongo-27017", "dmw-mongo-27017-data"), DEFAULT_PORT)  # type: ignore[attr-defined]
    before = settings_text(tmp_path)
    docker = FakeDocker(mongo, {})
    docker.answering.add(DEFAULT_PORT)
    docker.daemon_up = False
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 1
    assert mongo.stop_database(DEFAULT_PORT, settings_record(tmp_path)) == 1

    assert docker.calls == []
    assert all("Start Docker Desktop" in said for said in docker.said)
    assert all("dmw-mongo-27017" in said for said in docker.said)
    assert settings_text(tmp_path) == before


def test_nothing_answering_and_docker_down_says_what_to_start(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    docker = FakeDocker(mongo, {})
    docker.daemon_up = False
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 1

    assert docker.inspected == []
    assert docker.calls == []
    assert "Docker is not installed or does not respond" in docker.said[0]
    assert not (tmp_path / "settings.env").exists()


@pytest.mark.parametrize(
    ("installed", "outcome", "available"),
    [
        (False, None, False),
        (True, 0, True),
        (True, 1, False),
        (True, "timeout", False),
    ],
)
def test_docker_counts_as_available_only_when_its_daemon_responds(
    mongo: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    *,
    installed: bool,
    outcome: int | str | None,
    available: bool,
) -> None:
    monkeypatch.setattr(mongo.shutil, "which", lambda _name: "docker" if installed else None)

    def version(arguments: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
        assert arguments[1:3] == ["version", "--format"]
        if outcome == "timeout":
            raise subprocess.TimeoutExpired(arguments, 30)
        return subprocess.CompletedProcess(arguments, int(str(outcome)), "28.5.1\n", "")

    monkeypatch.setattr(mongo.subprocess, "run", version)

    assert mongo._docker_available() is available  # noqa: SLF001
