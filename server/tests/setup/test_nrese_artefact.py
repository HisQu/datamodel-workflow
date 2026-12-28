"""Spec (nrese-image design, 20 Dec; orchestrator, 20 Dec): `just nrese-artefact` is a fleet job
bounded in the queue and in its run (a remote call's deadline, one of DMW's boundaries) and waited
for within both; it keeps a build only once it came back whole, of the pin, the binary the one
built, and otherwise keeps nothing and says why. Its store holds the build of the pin and the one
made before it, so a rollback's archive can still be packed; it removes older builds it made, and
never a folder it did not make. The fleet is a stand-in; fictional folders under tmp_path only."""

from __future__ import annotations

import hashlib
import importlib
import subprocess
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from tests.setup.test_deploy_archive import committed

if TYPE_CHECKING:
    from types import ModuleType

PINS: Final = ("a" * 40, "b" * 40, "c" * 40)
PIN: Final = PINS[0]
VERSIONS: Final = (
    f'python = "3.13"\nimage = []\ntool = []\naction = []\n'
    f'[[built_image]]\nname = "nrese"\ncommit = "{PIN}"\n'
)


@pytest.fixture
def artefact(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """nrese_artefact over a fictional commit pinning `PIN`, its store under tmp_path."""
    module = importlib.import_module("nrese_artefact")
    monkeypatch.setattr(module, "REPOSITORY_ROOT", tmp_path / "dmw")
    committed(tmp_path / "dmw", {"versions.toml": VERSIONS})
    monkeypatch.setattr(module, "ARTEFACTS", tmp_path / "store")
    return module


class _Fleet:
    """The fleet as `submit` sees it: the job it was given, how long it was waited for, and
    what its end and its results are."""

    def __init__(self, state: str, results: str) -> None:
        self.state, self.results = state, results
        self.spec: dict[str, object] = {}
        self.waited_seconds = 0.0

    def submit(self, _cli: str, spec: dict[str, object]) -> str:
        self.spec = spec
        return "dmw-nrese-artefact-fictional"

    def wait(self, _cli: str, _job: str, deadline: float) -> dict[str, str]:
        self.waited_seconds = deadline - time.monotonic()
        return {"state": self.state}

    def call(self, _cli: str, *arguments: str, timeout: float | None = None) -> object:
        assert timeout is not None  # the fetch is bounded
        if self.results == "fetch times out":
            command = "fleet results"
            raise subprocess.TimeoutExpired(command, timeout)
        folder = Path(arguments[arguments.index("--to") + 1]) / "dmw-nrese-artefact-fictional"
        if self.results in {"whole", "of another pin"}:
            _build(folder / "nrese", PIN if self.results == "whole" else PINS[1])
        return subprocess.CompletedProcess(arguments, 0)


def _build(folder: Path, pin: str) -> None:
    folder.mkdir(parents=True)
    binary = b"fictional NRESE"
    digest = hashlib.sha256(binary).hexdigest()
    (folder / "nrese-server").write_bytes(binary)
    (folder / "nrese-server.sha256").write_text(f"{digest}  nrese-server\n")
    (folder / "LICENSE-MIT").write_text("Fictional MIT\n")
    (folder / "LICENSE-APACHE").write_text("Fictional Apache\n")
    (folder / "build.json").write_text(f'{{"commit": "{pin}", "sha256": "{digest}"}}')


def _run(artefact: ModuleType, monkeypatch: pytest.MonkeyPatch, fleet: _Fleet) -> int:
    for name in ("submit", "wait", "call"):
        monkeypatch.setattr(artefact.fleet, name, getattr(fleet, name))
    monkeypatch.setattr(artefact.fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(artefact.fleet, "owner", lambda: "fictional owner")
    result: int = artefact.main(["submit"])
    return result


def test_the_job_is_bounded_in_the_queue_and_its_run_and_waited_for_within_both(
    artefact: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fleet = _Fleet("done", "whole")

    assert _run(artefact, monkeypatch, fleet) == 0

    deadlines = artefact.DEADLINES
    assert fleet.spec["start_deadline_min"] == deadlines.start_minutes > 0
    assert fleet.spec["step_deadline_min"] == deadlines.run_minutes > 0
    # The waiter gives up only after the fleet would have dropped or stopped the job.
    bound = (deadlines.start_minutes + deadlines.run_minutes) * 60
    assert bound < fleet.waited_seconds <= deadlines.waiter_minutes * 60
    assert (artefact.ARTEFACTS / PIN / "nrese-server").read_bytes() == b"fictional NRESE"


@pytest.mark.parametrize(
    ("ending", "said"),
    [
        (("cancelled", "whole"), "ended cancelled"),
        (("done", "fetch times out"), "could not be fetched"),
        (("done", "nothing"), "could not be fetched"),
        (("done", "of another pin"), "not the pin"),
    ],
)
def test_a_job_that_does_not_bring_back_the_pins_build_keeps_nothing_and_says_why(
    artefact: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    ending: tuple[str, str],
    said: str,
) -> None:
    assert _run(artefact, monkeypatch, _Fleet(*ending)) == 1

    assert said in capsys.readouterr().err
    assert not (artefact.ARTEFACTS / PIN).exists()


def test_it_keeps_the_pin_and_the_one_before_and_nothing_it_did_not_make(
    artefact: ModuleType,
) -> None:
    store = artefact.ARTEFACTS
    (store / "kept by hand").mkdir(parents=True)
    (store / "made.json").write_text('["kept by hand"]')  # a record that names no pin

    for pin in PINS:
        (store / pin).mkdir()
        artefact.keep_recent(pin)

    assert sorted(path.name for path in store.iterdir() if path.is_dir()) == [
        PINS[1],
        PINS[2],
        "kept by hand",
    ]


@pytest.mark.parametrize("record", ["the one before it", "a cut record"])
def test_building_a_kept_pin_again_removes_nothing_else(artefact: ModuleType, record: str) -> None:
    store = artefact.ARTEFACTS
    for pin in PINS[:2]:
        (store / pin).mkdir(parents=True)
        artefact.keep_recent(pin)
    if record == "a cut record":
        (store / "made.json").write_text('["aaaa')  # an interrupted write

    artefact.keep_recent(PINS[1])

    assert sorted(path.name for path in store.iterdir() if path.is_dir()) == list(PINS[:2])


class _Host:
    """A fleet host as `collect` sees it: what it ran, and a binary naming `named` revision."""

    def __init__(self, named: str, image: str = "sha256:fictional") -> None:
        self.named, self.image = named, image
        self.ran: list[list[str]] = []

    def run(self, argv: list[str], _cwd: Path, *_args: object, **_kw: object) -> str:
        self.ran.append(argv[1:])
        evaluated = {"nrese_image": "dmw-nrese:fictional", "nrese_target_cpu": "x86-64-v3"}
        if argv[1:2] == ["--evaluate"]:
            return evaluated.get(argv[2], "https://example.invalid/owl-rs.git")
        return f"nrese-server 1.5.0 {self.named}" if argv[1:] == ["--version"] else ""

    def docker_lines(self, _docker: str, *argv: str, **_kw: object) -> list[str]:
        if argv[0] == "cp":
            Path(argv[2]).write_bytes(b"fictional NRESE")
        return []

    def run_docker(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
        said = self.image if argv[1] == "create" else ""
        return subprocess.CompletedProcess(argv, 0, said, "")


@pytest.mark.parametrize("named", ["the pin", "another revision"])
def test_the_job_builds_the_pin_itself_and_records_only_a_binary_naming_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, named: str
) -> None:
    """Even where the host holds an image under the pin's tag, made some other way."""
    artefact = importlib.import_module("nrese_artefact")
    pin = artefact.pinned_versions.load().built_images["nrese"]
    host = _Host(pin if named == "the pin" else "f" * 40)
    monkeypatch.setattr(artefact, "run", host.run)
    monkeypatch.setattr(artefact, "docker_lines", host.docker_lines)
    monkeypatch.setattr(artefact, "run_docker", host.run_docker)
    monkeypatch.setenv("FLEET_JOB", "fictional-job")
    monkeypatch.setattr(artefact, "_git", lambda *_arguments: b"Fictional licence\n")
    monkeypatch.setattr(artefact, "tool", lambda name: name)

    if named == "the pin":
        artefact.collect(tmp_path)
        assert f'"commit": "{pin}"' in (tmp_path / "build.json").read_text()
    else:
        with pytest.raises(artefact.GateError, match="not the pin"):
            artefact.collect(tmp_path)
        assert not (tmp_path / "build.json").exists()
    assert ["nrese-build"] in host.ran  # built, never taken as found


def test_a_build_on_another_host_records_the_same_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec (orchestrator, 20 Dec): nothing the archive takes from a build varies by host or by
    time; two hosts whose images differ in id keep the same files."""
    artefact = importlib.import_module("nrese_artefact")
    pin = artefact.pinned_versions.load().built_images["nrese"]
    monkeypatch.setattr(artefact, "_git", lambda *_arguments: b"Fictional licence\n")
    monkeypatch.setattr(artefact, "tool", lambda name: name)
    monkeypatch.setenv("FLEET_JOB", "fictional-job")
    kept = []
    for image in ("sha256:one-host", "sha256:another-host"):
        host = _Host(pin, image)
        monkeypatch.setattr(artefact, "run", host.run)
        monkeypatch.setattr(artefact, "docker_lines", host.docker_lines)
        monkeypatch.setattr(artefact, "run_docker", host.run_docker)
        (tmp_path / image[7:]).mkdir()
        artefact.collect(tmp_path / image[7:])
        kept.append({name: (tmp_path / image[7:] / name).read_bytes() for name in artefact.PARTS})

    assert kept[0] == kept[1]


def test_a_build_with_other_bytes_than_the_commit_records_is_not_kept(
    artefact: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Spec (orchestrator, 20 Dec): the build is refused naming both hashes, and nothing kept."""
    other = "e" * 64
    recording = tmp_path / "recording"
    committed(recording, {"versions.toml": f'{VERSIONS}sha256 = "{other}"\n'})
    monkeypatch.setattr(artefact, "REPOSITORY_ROOT", recording)

    assert _run(artefact, monkeypatch, _Fleet("done", "whole")) == 1

    built = hashlib.sha256(b"fictional NRESE").hexdigest()
    assert f"is sha256 {built}; versions.toml at" in (said := capsys.readouterr().err)
    assert f"records {other}" in said
    assert not (artefact.ARTEFACTS / PIN).exists()


class _Images:
    """A host's Docker images: by id, the pin of our label (None without the label) and whether a
    container uses it. It refuses what Docker refuses, and lets a forced removal or a prune show."""

    def __init__(self, images: dict[str, tuple[str | None, bool]]) -> None:
        self.images = images
        self.commands: list[list[str]] = []

    def run_docker(self, argv: list[str]) -> subprocess.CompletedProcess[str]:
        self.commands.append(argv[1:])
        code, said, error = 0, "", ""
        match argv[1:]:
            case ["image", "ls", *options]:
                ours = "--filter=label=dmw.nrese-artefact" in options
                said = "\n".join(i for i, (pin, _) in self.images.items() if pin or not ours)
            case ["image", "inspect", _, image]:
                said = self.images[image][0] or ""
            case ["image", "rm", image] if self.images[image][1]:
                code, error = 1, "conflict: unable to delete, image is being used by a container"
            case ["image", "rm", image]:
                del self.images[image]
            case other:
                pytest.fail(f"not a command for this: {other}")
        return subprocess.CompletedProcess(argv, code, said, error)


# Spec: the fleet's owner, 27 Dec 2026 (office-pc's grant for image builds): after a build, only our
# own older images go: those with our label and another pin, by their exact id, never forced and
# never by a prune. Another owner's image, this pin's, one whose label is no pin, and one that a
# container of a running job uses all stay.
def test_a_build_removes_only_our_images_of_another_pin_that_nothing_uses(
    artefact: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    older, used = "e" * 40, "f" * 40
    host = _Images(
        {
            "sha256:this-pin": (PIN, False),
            "sha256:older": (older, False),
            "sha256:older-used": (used, True),
            "sha256:no-pin": ("latest", False),
            "sha256:colleagues": (None, False),
        }
    )
    monkeypatch.setattr(artefact, "run_docker", host.run_docker)

    artefact.remove_older("docker", PIN)

    assert sorted(host.images) == [
        "sha256:colleagues", "sha256:no-pin", "sha256:older-used", "sha256:this-pin",
    ]  # fmt: skip
    removals = [command for command in host.commands if command[1] not in {"ls", "inspect"}]
    assert removals == [["image", "rm", "sha256:older"], ["image", "rm", "sha256:older-used"]]
    said = capsys.readouterr().out
    assert "removed" in said
    assert "being used by a container" in said


# Spec: the same: a job that found an image holds it from that look on, by a container made from it
# that Docker counts; the fleet counts it too, so it has the limits its job declares. A host without
# the image is told apart from a Docker that failed, and never fetches one of that name.
@pytest.mark.parametrize(
    ("code", "error", "found"),
    [(0, "", True), (1, "Error response from daemon: No such image: dmw-nrese:x", False)],
)
def test_a_found_image_is_held_by_a_declared_container(
    artefact: ModuleType, monkeypatch: pytest.MonkeyPatch, code: int, error: str, *, found: bool
) -> None:
    made: list[list[str]] = []

    def run_docker(argv: list[str]) -> subprocess.CompletedProcess[str]:
        made.append(argv)
        return subprocess.CompletedProcess(argv, code, "", error)

    monkeypatch.setattr(artefact, "run_docker", run_docker)

    labels = {"fleet.job": "fictional-job"}
    assert artefact.held("docker", "dmw-nrese:x", name="holder", labels=labels) is found

    ((_docker, verb, *options, image),) = made
    assert (verb, image) == ("create", "dmw-nrese:x")
    assert {"--pull=never", "--name=holder", "--memory=128m", "--cpus=0.1"} < set(options)
    assert "fleet.job=fictional-job" in options


# Spec: the orchestrator, 28 Dec 2026: between a build and its hold another job's build of another
# pin may remove the image as an older one; then it is built again, three times at most, and a lane
# never goes on without its image.
@pytest.mark.parametrize("removed", [0, 2, 3])
def test_an_image_another_job_removed_before_its_hold_is_built_again(
    artefact: ModuleType, removed: int
) -> None:
    built: list[str] = []

    def build_and_hold() -> None:
        artefact.build_and_hold(lambda: built.append("image"), lambda: len(built) > removed)

    if removed < 3:
        build_and_hold()
    else:
        with pytest.raises(artefact.GateError, match="another job removed it"):
            build_and_hold()
    assert len(built) == min(removed + 1, 3)


# Spec: the justfile's `just nrese-artefact <commit>`, "for an older commit whose build is gone from
# the store", a rollback's: the job runs that commit's code. One from before 28 Dec 2026 sets no
# limits on its container, so its job declares none and keeps the kind it had.
@pytest.mark.parametrize("older", [True, False])
def test_an_older_commits_job_declares_nothing_its_code_does_not_limit(
    artefact: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, older: bool
) -> None:
    code = "docker create" if older else "docker create, limited as NRESE_COPY declares it"
    committed(tmp_path / "of", {"versions.toml": VERSIONS, "scripts/nrese_artefact.py": code})
    monkeypatch.setattr(artefact, "REPOSITORY_ROOT", tmp_path / "of")
    fleet = _Fleet("done", "whole")

    assert _run(artefact, monkeypatch, fleet) == 0

    assert fleet.spec["kind"] == ("dmw.gate-docker" if older else "dmw.gate-db")
    copy = {"name": "nrese-copy", "memory_gb": 0.125, "cpus": 0.1}
    assert fleet.spec.get("containers") == (None if older else [copy])
    requires = fleet.spec["requires"]
    assert isinstance(requires, dict)
    assert requires["hosts"] == ["khaleesi-wsl"]


def test_a_docker_that_fails_is_no_missing_image(
    artefact: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    down = subprocess.CompletedProcess(["docker"], 1, "", "Cannot connect to the Docker daemon")
    monkeypatch.setattr(artefact, "run_docker", lambda _argv: down)

    with pytest.raises(artefact.GateError, match="Cannot connect"):
        artefact.held("docker", "dmw-nrese:x", name="holder", labels={})
