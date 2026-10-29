"""`just db-start` and `just db-stop` (scripts/local_mongo.py): which container a first start
chooses for a port, and that every container is checked against Docker, its port and its
volume, before it is started or stopped. Docker is replaced by fakes (mongo_support.py)."""

from __future__ import annotations

import subprocess
from itertools import pairwise
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms import compact_json_text
from tests.setup.mongo_support import (
    DEFAULT_PORT,
    OTHER_PORT,
    FakeDocker,
    legacy,
    published,
    settings_record,
    settings_text,
)

if TYPE_CHECKING:
    from pathlib import Path
    from types import ModuleType


# ---------------------------------------------------------------- the first choice


@pytest.mark.parametrize(
    ("legacy_port", "requested", "container", "volume"),
    [
        (None, DEFAULT_PORT, "dmw-mongo", "dmw-mongo-data"),
        (None, OTHER_PORT, "dmw-mongo-27141", "dmw-mongo-27141-data"),
        (OTHER_PORT, OTHER_PORT, "dmw-mongo", "dmw-mongo-data"),
        (OTHER_PORT, DEFAULT_PORT, "dmw-mongo-27017", "dmw-mongo-27017-data"),
        (DEFAULT_PORT, DEFAULT_PORT, "dmw-mongo", "dmw-mongo-data"),
        (DEFAULT_PORT, OTHER_PORT, "dmw-mongo-27141", "dmw-mongo-27141-data"),
    ],
)
def test_dmw_mongo_serves_only_the_port_it_publishes(
    mongo: ModuleType, legacy_port: int | None, requested: int, container: str, volume: str
) -> None:
    binding = (
        mongo.ContainerAbsent()
        if legacy_port is None
        else published(mongo, legacy_port, "dmw-mongo-data")
    )

    resolved = mongo.container_for_port(requested, legacy(mongo, binding))

    assert (resolved.name, resolved.volume) == (container, volume)


def test_a_legacy_container_without_a_named_volume_is_refused_with_a_reason(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`db-start` always mounted a named volume. A `dmw-mongo` on this port without one was
    made by hand; promising it `dmw-mongo-data` would only fail the next check, so the
    choice itself refuses it."""
    by_hand = mongo.PublishedPort(OTHER_PORT, None)
    with pytest.raises(mongo.ContainerUnresolvedError, match="no named volume"):
        mongo.container_for_port(OTHER_PORT, legacy(mongo, by_hand))

    docker = FakeDocker(mongo, {"dmw-mongo": ("exited", by_hand)})
    docker.install(mongo, monkeypatch)
    assert mongo.start_database(OTHER_PORT, settings_record(tmp_path)) == 1
    assert docker.calls == []
    assert not (tmp_path / "settings.env").exists()


def test_an_unreadable_legacy_port_stops_with_what_to_check(mongo: ModuleType) -> None:
    unknown = mongo.PortUnknown("it publishes no host port for 27017")

    with pytest.raises(mongo.ContainerUnresolvedError) as raised:
        mongo.container_for_port(OTHER_PORT, legacy(mongo, unknown))

    message = str(raised.value)
    assert "docker port dmw-mongo" in message
    assert "docker rm dmw-mongo" in message
    assert "dmw-mongo-data" in message


# ---------------------------------------------------------------- checked against Docker


def test_a_recorded_container_now_on_another_port_is_refused(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Review of 91b5ea6a: a stale or hand-edited record for 27017 named a container that
    now publishes 27141, and `db-stop` stopped it."""
    record = settings_record(tmp_path)
    record.record(mongo.MongoContainer("dmw-mongo", "dmw-mongo-data"), DEFAULT_PORT)  # type: ignore[attr-defined]
    elsewhere = published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("running", elsewhere)})
    docker.install(mongo, monkeypatch)

    assert mongo.stop_database(DEFAULT_PORT, settings_record(tmp_path)) == 1
    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 1

    assert docker.calls == [], "the other installation's container is left alone"
    assert all("publishes port 27141" in said for said in docker.said)
    assert all("LOCAL_MONGO_CONTAINER" in said for said in docker.said), "says what to fix"


def test_a_recorded_container_with_another_volume_is_refused(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    record = settings_record(tmp_path)
    record.record(mongo.MongoContainer("dmw-mongo-27017", "dmw-mongo-27017-data"), DEFAULT_PORT)  # type: ignore[attr-defined]
    other_volume = published(mongo, DEFAULT_PORT, "someone-elses-data")
    docker = FakeDocker(mongo, {"dmw-mongo-27017": ("exited", other_volume)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 1
    assert mongo.stop_database(DEFAULT_PORT, settings_record(tmp_path)) == 1

    assert docker.calls == []
    assert all("someone-elses-data" in said for said in docker.said)


def test_the_default_port_leaves_a_legacy_container_of_another_port_alone(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Review of 8f5bc146 (P2): `db-stop` for 27017 stopped the 27141 installation's
    `dmw-mongo`."""
    legacy = published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("running", legacy)})
    docker.install(mongo, monkeypatch)

    assert mongo.stop_database(DEFAULT_PORT, settings_record(tmp_path)) == 0
    assert docker.calls == [], "the other installation keeps running"

    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 0
    (run,) = docker.calls
    assert run[:4] == ("run", "--detach", "--name", "dmw-mongo-27017")
    assert "127.0.0.1:27017:27017" in run
    assert "dmw-mongo-27017-data:/data/db" in run


@pytest.mark.parametrize("requested", [DEFAULT_PORT, OTHER_PORT])
def test_a_legacy_container_with_an_unreadable_port_is_never_replaced(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, requested: int
) -> None:
    """Review of 8f5bc146 (P1): an existing `dmw-mongo` whose port could not be read fell
    back to a new, empty `dmw-mongo-<port>`, so the app silently switched databases."""
    unknown = mongo.PortUnknown("permission denied")
    docker = FakeDocker(mongo, {"dmw-mongo": ("exited", unknown)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(requested, settings_record(tmp_path)) == 1
    assert mongo.stop_database(requested, settings_record(tmp_path)) == 1

    assert docker.calls == [], "no container is created, started or stopped"
    assert all("docker port dmw-mongo" in said for said in docker.said)
    assert not (tmp_path / "settings.env").exists(), "nothing is recorded"


def test_a_new_port_gets_a_new_container_with_its_own_volume(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    legacy = published(mongo, DEFAULT_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("running", legacy)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, settings_record(tmp_path)) == 0

    (run,) = docker.calls
    assert run[:4] == ("run", "--detach", "--name", "dmw-mongo-27141")
    assert "127.0.0.1:27141:27017" in run
    assert "dmw-mongo-27141-data:/data/db" in run


# Spec: F39 review S1 (29 Oct 2026): a first Path A start applies the same
# open-file and log limits as the other Mongo containers, retaining its named volume.
def test_a_first_start_limits_open_files_and_logs_on_the_persistent_mongod(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    docker = FakeDocker(mongo, {})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, settings_record(tmp_path)) == 0

    (run,) = docker.calls
    options = set(pairwise(run[: run.index(mongo.MONGO_IMAGE)]))
    assert ("--ulimit", "nofile=64000:64000") in options
    assert ("--log-driver", "json-file") in options
    assert ("--log-opt", "max-size=50m") in options
    assert ("--log-opt", "max-file=3") in options
    assert ("--volume", "dmw-mongo-27141-data:/data/db") in options
    assert "--rm" not in run
    assert "--tmpfs" not in run


def test_a_stopped_outdated_container_is_replaced_on_the_same_volume(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """versions.toml moved MongoDB on, or the container predates MongoDB Search's replica set:
    the next start runs the pinned image as a replica-set member on the old data, on the network
    it shares with its mongot, and then starts MongoDB Search beside it."""
    stopped = published(mongo, OTHER_PORT, "dmw-mongo-27141-data")
    docker = FakeDocker(mongo, {"dmw-mongo-27141": ("exited", stopped)})
    docker.images["dmw-mongo-27141"] = "mongo:8.0"
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, settings_record(tmp_path)) == 0

    removal, run = docker.calls
    assert removal == ("rm", "dmw-mongo-27141")
    assert run[:4] == ("run", "--detach", "--name", "dmw-mongo-27141")
    assert "dmw-mongo-27141-data:/data/db" in run
    image = run.index(mongo.MONGO_IMAGE)
    assert run[image + 1 :] == mongo.mongo_search.MONGOD_COMMAND
    assert run[run.index("--network") + 1] == "dmw-mongo-27141-net"
    assert docker.search == [("dmw-mongo-27141", False)]


def test_a_stopped_container_of_the_pinned_image_is_started(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    stopped = published(mongo, OTHER_PORT, "dmw-mongo-27141-data")
    docker = FakeDocker(mongo, {"dmw-mongo-27141": ("exited", stopped)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, settings_record(tmp_path)) == 0

    assert docker.calls == [("start", "dmw-mongo-27141")]


# Spec: F39 review S2: an otherwise-current container with old host limits is
# recreated on its named volume when stopped, and refused without changes when running.
@pytest.mark.parametrize(
    "drift", ["missing", "soft", "hard", "driver", "max-size", "max-file", None]
)
@pytest.mark.parametrize("running", [False, True])
def test_existing_containers_must_have_the_current_file_and_log_limits(
    mongo: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    drift: str | None,
    *,
    running: bool,
) -> None:
    name, volume = "dmw-mongo-27141", "dmw-mongo-27141-data"
    current = mongo._container_current  # noqa: SLF001 - exercise the real currentness check
    docker = FakeDocker(
        mongo, {name: ("running" if running else "exited", published(mongo, OTHER_PORT, volume))}
    )
    if running:
        docker.answering.add(OTHER_PORT)
    docker.install(mongo, monkeypatch)
    monkeypatch.setattr(mongo, "_container_current", current)
    limits = {"Name": "nofile", "Soft": 64000, "Hard": 64000}
    options = {"max-size": "50m", "max-file": "3"}
    if drift in {"soft", "hard"}:
        limits[drift.capitalize()] = 1024
    elif drift is not None and drift in options:
        options.pop(drift)
    found = {
        "image": mongo.MONGO_IMAGE,
        "command": list(mongo.mongo_search.MONGOD_COMMAND),
        "networks": {f"{name}-net": {}},
        "ulimits": None if drift == "missing" else [limits],
        "logging": {
            "Type": "local" if drift == "driver" else "json-file",
            "Config": {} if drift == "missing" else options,
        },
    }

    def inspect(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        assert argv[:3] == ["docker", "container", "inspect"]
        return subprocess.CompletedProcess(argv, 0, compact_json_text(found), "")

    monkeypatch.setattr(mongo.subprocess, "run", inspect)

    code = mongo.start_database(OTHER_PORT, settings_record(tmp_path))

    if running:
        assert code == int(drift is not None)
        assert docker.calls == [], "a running server is never replaced"
        if drift is not None:
            assert docker.search == []
            assert any("`just db-stop`, then `just db-start`" in said for said in docker.said)
    else:
        assert code == 0
        if drift is None:
            assert docker.calls == [("start", name)]
        else:
            assert len(docker.calls) == 2, "old host limits require replacement, not docker start"
            removal, run = docker.calls
            assert removal == ("rm", name)
            assert ("--volume", f"{volume}:/data/db") in set(pairwise(run))
            assert "--rm" not in run
            assert set(
                zip(
                    mongo.mongo_search.MONGO_CONTAINER_LIMITS[::2],
                    mongo.mongo_search.MONGO_CONTAINER_LIMITS[1::2],
                    strict=True,
                )
            ) <= set(pairwise(run))


# ---------------------------------------------------------------- already answering


def test_an_already_running_dmw_container_is_checked_and_recorded(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Review of 91b5ea6a: a running installation returned early and was never recorded."""
    running = published(mongo, OTHER_PORT, "dmw-mongo-27141-data")
    docker = FakeDocker(mongo, {"dmw-mongo-27141": ("running", running)})
    docker.answering.add(OTHER_PORT)
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, settings_record(tmp_path)) == 0

    assert docker.calls == []
    assert "LOCAL_MONGO_CONTAINER=dmw-mongo-27141\n" in settings_text(tmp_path)
    assert docker.search == [("dmw-mongo-27141", False)], "MongoDB Search starts beside it"


@pytest.mark.parametrize("light", [False, True])
def test_a_running_container_from_before_mongodb_search_is_named_not_replaced(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, light: bool
) -> None:
    """A running standalone may serve a running server: it is not replaced under it. Light
    mode needs no replica set; MongoDB Search does, so the default start fails."""
    running = published(mongo, OTHER_PORT, "dmw-mongo-27141-data")
    docker = FakeDocker(mongo, {"dmw-mongo-27141": ("running", running)})
    docker.images["dmw-mongo-27141"] = mongo.MONGO_IMAGE + "-standalone"
    docker.answering.add(OTHER_PORT)
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, settings_record(tmp_path), light=light) == int(
        not light
    )

    assert docker.calls == []
    assert docker.search == []
    assert any("`just db-stop`, then `just db-start`" in said for said in docker.said)


@pytest.mark.parametrize("light", [False, True])
def test_an_already_answering_native_service_serves_light_mode_only(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, light: bool
) -> None:
    """The installed service has no mongot beside it: the default start says so and points to
    light mode, which uses the service as before."""
    docker = FakeDocker(mongo, {})
    docker.answering.add(DEFAULT_PORT)
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path), light=light) == int(
        not light
    )

    assert docker.calls == []
    assert docker.said[0] == "MongoDB already answers on 127.0.0.1:27017."
    assert light or "`just db-start --light`" in docker.said[1]
    assert not (tmp_path / "settings.env").exists()


def test_an_answering_port_with_a_mismatched_container_is_refused(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    record = settings_record(tmp_path)
    container = mongo.MongoContainer("dmw-mongo-27017", "dmw-mongo-27017-data")
    record.record(container, DEFAULT_PORT)  # type: ignore[attr-defined]
    before = settings_text(tmp_path)
    elsewhere = published(mongo, OTHER_PORT, "dmw-mongo-27017-data")
    docker = FakeDocker(mongo, {"dmw-mongo-27017": ("running", elsewhere)})
    docker.answering.add(DEFAULT_PORT)
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, settings_record(tmp_path)) == 1

    assert docker.calls == []
    assert settings_text(tmp_path) == before, "a mismatch is never recorded"


# ---------------------------------------------------------------- reading Docker


def _inspection(ports: object, mounts: object) -> str:
    return compact_json_text({"ports": ports, "mounts": mounts}) + "\n"


BOUND: Final = {"27017/tcp": [{"HostIp": "127.0.0.1", "HostPort": "27141"}]}
DATA: Final = [{"Type": "volume", "Name": "dmw-mongo-data", "Destination": "/data/db"}]


@pytest.mark.parametrize(
    ("returncode", "stdout", "stderr", "expected"),
    [
        (0, _inspection(BOUND, DATA), "", ("published", "dmw-mongo-data")),
        (0, _inspection(BOUND, []), "", ("published", None)),
        (0, _inspection(BOUND, [{**DATA[0], "Type": "bind"}]), "", ("published", None)),
        (1, "", "Error response from daemon: No such container: dmw-mongo\n", ("absent", None)),
        (0, _inspection({}, DATA), "", ("unknown", None)),
        (0, _inspection(None, None), "", ("unknown", None)),
        (0, "not json\n", "", ("unknown", None)),
        (1, "", "error during connect: the Docker daemon is not running\n", ("unknown", None)),
    ],
)
def test_inspecting_reads_port_and_volume_and_tells_absent_from_unreadable(
    mongo: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    *,
    returncode: int,
    stdout: str,
    stderr: str,
    expected: tuple[str, str | None],
) -> None:
    def inspect(arguments: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
        assert arguments[:3] == ["docker", "container", "inspect"]
        return subprocess.CompletedProcess(arguments, returncode, stdout, stderr)

    monkeypatch.setattr(mongo.subprocess, "run", inspect)

    binding = mongo._inspect_container("dmw-mongo")  # noqa: SLF001

    match expected:
        case ("published", volume):
            assert binding == mongo.PublishedPort(OTHER_PORT, volume)
        case ("absent", _):
            assert binding == mongo.ContainerAbsent()
        case _:
            assert isinstance(binding, mongo.PortUnknown)
