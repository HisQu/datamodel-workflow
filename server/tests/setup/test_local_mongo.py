"""`just db-start` and `just db-stop` (scripts/local_mongo.py): the first start chooses a
container and volume and records them in the installation's settings.env
(scripts/local_settings.py); every later start and stop uses the recorded names, and every
container is checked against Docker before it is started or stopped. Docker is replaced by
fakes; nothing here starts a container."""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

import pytest

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from types import ModuleType

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"
DEFAULT_PORT: Final = 27017
OTHER_PORT: Final = 27141


@pytest.fixture
def mongo(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in ("local_mongo", "local_settings"):
        sys.modules.pop(name, None)
    return importlib.import_module("local_mongo")


def _record(folder: Path) -> object:
    """A fresh reader of an installation's settings.env, as a new `just` process makes."""
    settings = importlib.import_module("local_settings")
    return settings.SettingsContainerRecord(folder / "settings.env")


def _settings(folder: Path) -> str:
    return (folder / "settings.env").read_text(encoding="utf-8")


class _Named(Protocol):
    name: str


class FakeDocker:
    """Records `docker` calls. Containers map a name to its state and what inspecting it
    returns; `run` creates one. `answering` is the set of ports something answers on."""

    def __init__(self, mongo: ModuleType, containers: dict[str, tuple[str, object]]) -> None:
        self.mongo = mongo
        self.containers = containers
        self.calls: list[tuple[str, ...]] = []
        self.said: list[str] = []
        self.answering: set[int] = set()

    def install(self, mongo: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        self.mongo = mongo
        monkeypatch.setattr(mongo.shutil, "which", lambda _name: "docker")
        monkeypatch.setattr(mongo, "port_answers", lambda port: port in self.answering)
        monkeypatch.setattr(mongo, "_wait_for_container_mongo", lambda _container, _port: 0)
        monkeypatch.setattr(mongo, "_docker", self._docker)
        monkeypatch.setattr(mongo, "_container_state", self._state)
        monkeypatch.setattr(mongo, "_say", self.said.append)
        monkeypatch.setattr(mongo, "_inspect_container", self._inspect)

    def _inspect(self, name: str) -> object:
        found = self.containers.get(name)
        return found[1] if found else self.mongo.ContainerAbsent()

    def _docker(self, *arguments: str) -> None:
        self.calls.append(arguments)
        match arguments:
            case ("run", "--detach", "--name", name, "--publish", publish, "--volume", volume, *_):
                binding = self.mongo.PublishedPort(int(publish.split(":")[1]), volume.split(":")[0])
                self.containers[name] = ("running", binding)
            case ("start", name):
                self.containers[name] = ("running", self.containers[name][1])
            case ("stop", name):
                self.containers[name] = ("exited", self.containers[name][1])
            case _:
                pass

    def _state(self, container: _Named) -> str | None:
        found = self.containers.get(container.name)
        return found[0] if found else None


def _legacy(mongo: ModuleType, binding: object) -> object:
    return lambda name: binding if name == "dmw-mongo" else mongo.ContainerAbsent()


def _published(mongo: ModuleType, port: int, volume: str) -> object:
    return mongo.PublishedPort(port, volume)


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
        else _published(mongo, legacy_port, "dmw-mongo-data")
    )

    resolved = mongo.container_for_port(requested, _legacy(mongo, binding))

    assert (resolved.name, resolved.volume) == (container, volume)


def test_a_legacy_container_without_a_named_volume_is_refused_with_a_reason(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`db-start` always mounted a named volume. A `dmw-mongo` on this port without one was
    made by hand; promising it `dmw-mongo-data` would only fail the next check, so the
    choice itself refuses it."""
    by_hand = mongo.PublishedPort(OTHER_PORT, None)
    with pytest.raises(mongo.ContainerUnresolvedError, match="no named volume"):
        mongo.container_for_port(OTHER_PORT, _legacy(mongo, by_hand))

    docker = FakeDocker(mongo, {"dmw-mongo": ("exited", by_hand)})
    docker.install(mongo, monkeypatch)
    assert mongo.start_database(OTHER_PORT, _record(tmp_path)) == 1
    assert docker.calls == []
    assert not (tmp_path / "settings.env").exists()


def test_an_unreadable_legacy_port_stops_with_what_to_check(mongo: ModuleType) -> None:
    unknown = mongo.PortUnknown("it publishes no host port for 27017")

    with pytest.raises(mongo.ContainerUnresolvedError) as raised:
        mongo.container_for_port(OTHER_PORT, _legacy(mongo, unknown))

    message = str(raised.value)
    assert "docker port dmw-mongo" in message
    assert "docker rm dmw-mongo" in message
    assert "dmw-mongo-data" in message


# ---------------------------------------------------------------- the record


def test_an_existing_installation_records_its_legacy_container_on_its_next_start(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    legacy = _published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("exited", legacy)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, _record(tmp_path)) == 0
    assert mongo.stop_database(OTHER_PORT, _record(tmp_path)) == 0

    assert docker.calls == [("start", "dmw-mongo"), ("stop", "dmw-mongo")]
    assert _settings(tmp_path) == (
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
    legacy = _published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("exited", legacy)})
    docker.install(mongo, monkeypatch)
    assert mongo.start_database(OTHER_PORT, _record(installation_a)) == 0

    assert mongo.start_database(DEFAULT_PORT, _record(installation_b)) == 0
    assert mongo.stop_database(DEFAULT_PORT, _record(installation_b)) == 0
    del docker.containers["dmw-mongo"]  # A is removed: `docker rm -f dmw-mongo`
    docker.calls.clear()

    assert mongo.start_database(DEFAULT_PORT, _record(installation_b)) == 0
    assert mongo.stop_database(DEFAULT_PORT, _record(installation_b)) == 0

    assert docker.calls == [("start", "dmw-mongo-27017"), ("stop", "dmw-mongo-27017")]
    assert "dmw-mongo" not in docker.containers, "nothing was created in A's place"


def test_recorded_names_survive_a_restart_and_win_over_inference(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """B records `dmw-mongo-27017` while `dmw-mongo` belongs to 27141. After that container
    is gone, inference alone would answer `dmw-mongo`; a new process keeps B's record."""
    legacy = _published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("running", legacy)})
    docker.install(mongo, monkeypatch)
    assert mongo.start_database(DEFAULT_PORT, _record(tmp_path)) == 0
    assert mongo.stop_database(DEFAULT_PORT, _record(tmp_path)) == 0
    del docker.containers["dmw-mongo"]

    for name in ("local_mongo", "local_settings"):
        sys.modules.pop(name, None)
    restarted = importlib.import_module("local_mongo")
    docker.install(restarted, monkeypatch)
    # B's container, as the reloaded module's classes describe it in a new process.
    own = restarted.PublishedPort(DEFAULT_PORT, "dmw-mongo-27017-data")
    docker.containers = {"dmw-mongo-27017": ("exited", own)}
    docker.calls.clear()

    assert restarted.start_database(DEFAULT_PORT, _record(tmp_path)) == 0

    assert docker.calls == [("start", "dmw-mongo-27017")]


def test_another_port_infers_and_records_anew(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """After `configure-local` changes `mongo_port`, the old record names another port."""
    docker = FakeDocker(mongo, {})
    docker.install(mongo, monkeypatch)
    assert mongo.start_database(DEFAULT_PORT, _record(tmp_path)) == 0

    assert mongo.start_database(OTHER_PORT, _record(tmp_path)) == 0

    assert docker.calls[-1][:4] == ("run", "--detach", "--name", "dmw-mongo-27141")
    assert "LOCAL_MONGO_CONTAINER=dmw-mongo-27141\n" in _settings(tmp_path)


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

    assert mongo.start_database(DEFAULT_PORT, _record(tmp_path)) == 1
    assert mongo.stop_database(DEFAULT_PORT, _record(tmp_path)) == 1

    assert docker.calls == [], "nothing is created, started or stopped"
    assert all("incomplete or malformed MongoDB record" in said for said in docker.said)
    assert _settings(tmp_path) == settings, "the record is left for the owner to repair"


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
    record = _record(tmp_path)
    container = mongo.MongoContainer("dmw-mongo-27017", "dmw-mongo-27017-data")

    with pytest.raises(OSError, match="interrupted"):
        record.record(container, DEFAULT_PORT)  # type: ignore[attr-defined]

    assert _settings(tmp_path) == before
    assert sorted(path.name for path in tmp_path.iterdir()) == ["settings.env"], "no temp file"


# ---------------------------------------------------------------- checked against Docker


def test_a_recorded_container_now_on_another_port_is_refused(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Review of 91b5ea6a: a stale or hand-edited record for 27017 named a container that
    now publishes 27141, and `db-stop` stopped it."""
    record = _record(tmp_path)
    record.record(mongo.MongoContainer("dmw-mongo", "dmw-mongo-data"), DEFAULT_PORT)  # type: ignore[attr-defined]
    elsewhere = _published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("running", elsewhere)})
    docker.install(mongo, monkeypatch)

    assert mongo.stop_database(DEFAULT_PORT, _record(tmp_path)) == 1
    assert mongo.start_database(DEFAULT_PORT, _record(tmp_path)) == 1

    assert docker.calls == [], "the other installation's container is left alone"
    assert all("publishes port 27141" in said for said in docker.said)
    assert all("LOCAL_MONGO_CONTAINER" in said for said in docker.said), "says what to fix"


def test_a_recorded_container_with_another_volume_is_refused(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    record = _record(tmp_path)
    record.record(mongo.MongoContainer("dmw-mongo-27017", "dmw-mongo-27017-data"), DEFAULT_PORT)  # type: ignore[attr-defined]
    other_volume = _published(mongo, DEFAULT_PORT, "someone-elses-data")
    docker = FakeDocker(mongo, {"dmw-mongo-27017": ("exited", other_volume)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, _record(tmp_path)) == 1
    assert mongo.stop_database(DEFAULT_PORT, _record(tmp_path)) == 1

    assert docker.calls == []
    assert all("someone-elses-data" in said for said in docker.said)


def test_the_default_port_leaves_a_legacy_container_of_another_port_alone(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Review of 8f5bc146 (P2): `db-stop` for 27017 stopped the 27141 installation's
    `dmw-mongo`."""
    legacy = _published(mongo, OTHER_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("running", legacy)})
    docker.install(mongo, monkeypatch)

    assert mongo.stop_database(DEFAULT_PORT, _record(tmp_path)) == 0
    assert docker.calls == [], "the other installation keeps running"

    assert mongo.start_database(DEFAULT_PORT, _record(tmp_path)) == 0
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

    assert mongo.start_database(requested, _record(tmp_path)) == 1
    assert mongo.stop_database(requested, _record(tmp_path)) == 1

    assert docker.calls == [], "no container is created, started or stopped"
    assert all("docker port dmw-mongo" in said for said in docker.said)
    assert not (tmp_path / "settings.env").exists(), "nothing is recorded"


def test_a_new_port_gets_a_new_container_with_its_own_volume(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    legacy = _published(mongo, DEFAULT_PORT, "dmw-mongo-data")
    docker = FakeDocker(mongo, {"dmw-mongo": ("running", legacy)})
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, _record(tmp_path)) == 0

    (run,) = docker.calls
    assert run[:4] == ("run", "--detach", "--name", "dmw-mongo-27141")
    assert "127.0.0.1:27141:27017" in run
    assert "dmw-mongo-27141-data:/data/db" in run


# ---------------------------------------------------------------- already answering


def test_an_already_running_dmw_container_is_checked_and_recorded(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Review of 91b5ea6a: a running installation returned early and was never recorded."""
    running = _published(mongo, OTHER_PORT, "dmw-mongo-27141-data")
    docker = FakeDocker(mongo, {"dmw-mongo-27141": ("running", running)})
    docker.answering.add(OTHER_PORT)
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(OTHER_PORT, _record(tmp_path)) == 0

    assert docker.calls == []
    assert "LOCAL_MONGO_CONTAINER=dmw-mongo-27141\n" in _settings(tmp_path)


def test_an_already_answering_native_service_is_used_and_nothing_recorded(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    docker = FakeDocker(mongo, {})
    docker.answering.add(DEFAULT_PORT)
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, _record(tmp_path)) == 0

    assert docker.calls == []
    assert docker.said == ["MongoDB already answers on 127.0.0.1:27017."]
    assert not (tmp_path / "settings.env").exists()


def test_an_answering_port_with_a_mismatched_container_is_refused(
    mongo: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    record = _record(tmp_path)
    container = mongo.MongoContainer("dmw-mongo-27017", "dmw-mongo-27017-data")
    record.record(container, DEFAULT_PORT)  # type: ignore[attr-defined]
    before = _settings(tmp_path)
    elsewhere = _published(mongo, OTHER_PORT, "dmw-mongo-27017-data")
    docker = FakeDocker(mongo, {"dmw-mongo-27017": ("running", elsewhere)})
    docker.answering.add(DEFAULT_PORT)
    docker.install(mongo, monkeypatch)

    assert mongo.start_database(DEFAULT_PORT, _record(tmp_path)) == 1

    assert docker.calls == []
    assert _settings(tmp_path) == before, "a mismatch is never recorded"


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
