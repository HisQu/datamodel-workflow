"""MongoDB Search beside DMW's mongod (scripts/mongo_search.py; content.md D-16): every stack runs
the same mongod command and mongot start, compose.yaml included, which cannot import them and
keeps literal copies. Light mode only leaves mongot out and sets the server's one engine setting."""

from __future__ import annotations

import importlib
import ipaddress
import json
import re
import shutil
import subprocess
import time
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final

import pytest

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]


def _mongo_search() -> ModuleType:
    return importlib.import_module("mongo_search")


SEARCH: Final = _mongo_search()


def _read(relative: str) -> str:
    return (REPOSITORY / relative).read_text(encoding="utf-8")


def _service(compose: str, name: str) -> str:
    return compose.split(f"\n  {name}:\n", 1)[1].split("\n\n", 1)[0]


# Spec: BV-7 (the fleet's step contract): the packaged install test's MongoDB takes the
# disposable stacks' open-file limit from their one owner, and keeps its data in tmpfs, so a
# fleet job's label cleanup leaves no unlabelled volume of it behind.
def test_the_packaged_install_mongodb_follows_the_disposable_stack_policy() -> None:
    script = _read("connector/packaging/unix/test-install-linux.sh")
    mongo_run = script.split('--name "$run-mongo"', 1)[0].rsplit("docker run", 1)[1]
    limits = SEARCH.MONGO_CONTAINER_LIMITS
    assert f"--ulimit {limits[limits.index('--ulimit') + 1]}" in mongo_run
    assert "--tmpfs /data/db --tmpfs /data/configdb" in mongo_run


# Spec: F39 review S3: both effective Compose services share the launcher's resource
# policy, including under production and light overrides (the shared-golden-test seam).
# It renders through the Docker CLI, so it runs in the gate's service stage, not the static one.
@pytest.mark.mongo_integration
@pytest.mark.parametrize(
    "overrides",
    [
        (),
        ("compose.production.yml",),
        ("compose.light.yaml",),
        ("compose.production.yml", "compose.light.yaml"),
    ],
)
def test_compose_runs_the_mongod_command_and_mongot_start_of_every_other_stack(
    tmp_path: Path, overrides: tuple[str, ...]
) -> None:
    compose = _read("compose.yaml")
    command = re.search(r"^    command: \[(.*)\]$", _service(compose, "mongo"), re.MULTILINE)
    mongot = _service(compose, "mongot")

    assert command is not None
    assert re.findall(r'"([^"]*)"', command[1]) == [
        *SEARCH.MONGOD_COMMAND,
        "--auth",
        "--keyFile",
        "/run/mongo/keyfile",
    ]
    assert f"      - {SEARCH.MONGOT_START.replace('$', '$$')}\n" in mongot + "\n"
    assert "ports:" not in mongot, "only mongod reaches mongot"

    # Render only copied, public configuration and empty secret fixtures. Compose
    # needs no daemon for config, and reads no installation settings from this checkout.
    for file in ("compose.yaml", *overrides, "light-mode.env"):
        (tmp_path / file).write_text(_read(file), encoding="utf-8")
    empty_env = tmp_path / ".local/dmw/compose.env"
    empty_env.parent.mkdir(parents=True)
    empty_env.write_text("", encoding="utf-8")
    docker = shutil.which("docker")
    assert docker is not None, "Docker Compose is required to check the shared launch contract"
    command_line = [docker, "compose", "--env-file", str(empty_env), "--profile", "*"]
    for file in ("compose.yaml", *overrides):
        command_line.extend(["-f", file])
    rendered = subprocess.run(  # noqa: S603 - fixed Compose config invocation, no containers
        [*command_line, "config", "--no-env-resolution", "--format", "json"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    effective = json.loads(rendered.stdout)
    limits = SEARCH.MONGO_CONTAINER_LIMITS
    expected = set(zip(limits[::2], limits[1::2], strict=True))
    for name in ("mongo", "mongot"):
        service = effective["services"][name]
        actual = {
            ("--ulimit", f"{key}={value['soft']}:{value['hard']}")
            for key, value in service.get("ulimits", {}).items()
        }
        logging = service.get("logging", {})
        actual.add(("--log-driver", logging.get("driver", "")))
        actual.update(
            ("--log-opt", f"{key}={value}") for key, value in logging.get("options", {}).items()
        )
        assert expected <= actual, f"{name} limits drifted under {overrides}: {actual}"


def test_mongot_config_and_replica_set_setup_name_the_same_user_and_members() -> None:
    config = _read(SEARCH.MONGOT_CONFIG)
    setup = _read(SEARCH.REPLICA_SET_SETUP)
    user = re.search(r'const MONGOT_USERNAME = "([^"]+)"', setup)
    member = re.search(r'const MEMBER_HOST = "([^"]+)"', setup)

    assert user is not None
    assert member is not None
    assert re.search(rf"^\s+username: {user[1]}$", config, re.MULTILINE)
    assert member[1] == f"{SEARCH.MONGO_ALIAS}:27017"
    assert f'hostAndPort: "{member[1]}"' in config
    assert f'address: "0.0.0.0:{SEARCH.MONGOT_GRPC_PORT}"' in config
    assert f"mongotHost={SEARCH.MONGOT_ALIAS}:{SEARCH.MONGOT_GRPC_PORT}" in SEARCH.MONGOD_COMMAND


# Spec: F39 (29 Oct 2026): both Mongo containers get 64000 open files and json-file
# logs rotated at 50 MB, retaining three files, instead of Docker's unsafe defaults.
def test_mongo_containers_raise_open_file_limits_and_bound_their_logs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runs: list[list[str]] = []

    def docker(
        argv: list[str], _password: str | None = None, **_options: float
    ) -> subprocess.CompletedProcess[str]:
        if argv[1] == "run":
            runs.append(argv)
        output = "127.0.0.1:27141\n" if argv[1] == "port" else "1"
        return subprocess.CompletedProcess(argv, 0, output, "")

    monkeypatch.setattr(SEARCH, "_docker", docker)
    stack = SEARCH.SearchStack.named("dmw-f39-test")

    SEARCH.start_disposable("docker", stack, {"dmw.owner": "f39-test"}, SEARCH.PROFILES["focused"])

    assert {argv[argv.index("--name") + 1] for argv in runs} == {stack.mongo, stack.mongot}
    for argv in runs:
        options = set(pairwise(argv))
        assert ("--ulimit", "nofile=64000:64000") in options
        assert ("--log-driver", "json-file") in options
        assert ("--log-opt", "max-size=50m") in options
        assert ("--log-opt", "max-file=3") in options


# Spec: the fleet owner's F61 (31 Oct 2026): a fleet job declares the containers its stack
# starts; on the host its runner stops the job when a container's --memory or --cpus differ
# from that declaration or a container lacks the fleet.job label. Each profile's stack starts
# exactly its declared containers, with those limits and the labels it is given.
@pytest.mark.parametrize("profile", sorted(SEARCH.PROFILES))
def test_each_profiles_stack_starts_exactly_its_declared_containers(
    monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    runs: list[list[str]] = []

    def docker(
        argv: list[str], _password: str | None = None, **_options: float
    ) -> subprocess.CompletedProcess[str]:
        if argv[1] == "run":
            runs.append(argv)
        output = "127.0.0.1:27141\n" if argv[1] == "port" else "1"
        return subprocess.CompletedProcess(argv, 0, output, "")

    monkeypatch.setattr(SEARCH, "_docker", docker)
    stack = SEARCH.SearchStack.named("dmw-f61-test")
    label = ("--label", "fleet.job=dmw-gate-docker-pytest-0000abcd-0000")
    labels = {"dmw.owner": "gate", "fleet.job": label[1].split("=", 1)[1]}

    SEARCH.start_disposable("docker", stack, labels, SEARCH.PROFILES[profile])

    declared = {each["name"]: each for each in SEARCH.PROFILES[profile].declared()}
    started = {argv[argv.index("--name") + 1]: argv for argv in runs}
    assert len(runs) == len(declared)
    for name, container in ((stack.mongo, "mongod"), (stack.mongot, "mongot")):
        options = dict(pairwise(started[name]))
        assert options["--memory"] == f"{declared[container]['memory_gb']:g}g", name
        assert float(options["--cpus"]) == declared[container]["cpus"], name
        assert label in set(pairwise(started[name])), name


def test_light_mode_sets_only_the_search_engine_and_leaves_mongot_out() -> None:
    """The server owns content.search_engine and its default; `--light` only picks the light
    value, from one file for both paths, and runs no mongot."""
    settings = [
        line for line in _read("light-mode.env").splitlines() if line and not line.startswith("#")
    ]
    light = _read("compose.light.yaml")
    justfile = _read("justfile")

    assert settings == ["DMW_CONTENT__SEARCH_ENGINE=sqlite_fts5"]
    assert "path: light-mode.env" in light
    assert "profiles:" in _service(light, "mongot")
    assert "mongot" not in _service(light, "server")
    assert justfile.count('"--env-file " + quote(light_mode_settings)') == 1
    assert "sqlite_fts5" not in justfile + _read("compose.yaml"), "no second copy of the value"


# Spec: gate-speed brief: a container that stops while starting fails at once, not after the
# timeout; one that still runs is waited for.
@pytest.mark.parametrize("running", [True, False])
def test_a_container_that_stopped_while_starting_fails_at_once(
    monkeypatch: pytest.MonkeyPatch, *, running: bool
) -> None:
    def docker(
        argv: list[str], _password: str | None = None, **_options: float
    ) -> subprocess.CompletedProcess[str]:
        if "inspect" in argv:
            return subprocess.CompletedProcess(argv, 0, str(running).lower(), "")
        return subprocess.CompletedProcess(argv, 7, "", "connection refused")

    answers = iter([False, True])
    stdlib_sleep = time.sleep
    monkeypatch.setattr(SEARCH, "_docker", docker)
    monkeypatch.setattr(
        SEARCH, "time", SimpleNamespace(monotonic=time.monotonic, sleep=lambda _seconds: None)
    )
    # Spec: P9b: suppressing this wait's sleeps leaves unrelated stdlib sleepers untouched.
    assert time.sleep is stdlib_sleep
    if running:
        SEARCH._wait_until("docker", "dmw-verify-x-mongot", lambda: next(answers))  # noqa: SLF001
    else:
        with pytest.raises(SEARCH.SearchStackError, match="stopped while starting"):
            SEARCH.wait_for_mongot("docker", SEARCH.SearchStack.named("dmw-verify-x"))


# Spec: Sol review 1 (27 Oct 2026): what `run` starts never outlives it, an interrupted start
# included, and a stack that could not be removed fails the run.
@pytest.mark.parametrize("left_over", [False, True])
def test_run_removes_its_stack_on_every_exit(
    monkeypatch: pytest.MonkeyPatch, *, left_over: bool
) -> None:
    removed: list[list[str]] = []

    def docker(
        argv: list[str], _password: str | None = None, **_options: float
    ) -> subprocess.CompletedProcess[str]:
        if "rm" in argv:
            removed.append(argv)
        exists = "inspect" in argv and left_over
        return subprocess.CompletedProcess(
            argv, 0 if exists else 1, "", "" if exists else "No such object"
        )

    def interrupted(*_args: object) -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr(SEARCH, "_docker", docker)
    monkeypatch.setattr(SEARCH, "start_disposable", interrupted)
    with pytest.raises(KeyboardInterrupt):
        SEARCH.main(["run", "--owner", "test", "dmw-verify-x", "true"])
    assert any("dmw-verify-x-mongo" in argv for argv in removed)

    monkeypatch.setattr(SEARCH, "start_disposable", lambda *_args: "mongodb://127.0.0.1:1")
    monkeypatch.setattr(
        SEARCH.subprocess, "run", lambda *_a, **_k: subprocess.CompletedProcess([], 0)
    )
    assert SEARCH.main(["run", "--owner", "test", "dmw-verify-x", "true"]) == int(left_over)


# Spec: gate-visible-ids review (Sol, 28 Oct): a stack started inside a gate carries the gate
# run's labels, so the gate's cleanup removes it even when an interrupt ends its launcher at once;
# the run exports them (docker_labels.py, batch 19), and outside one the owner stands alone.
@pytest.mark.parametrize(
    ("exported", "expected"),
    [
        ("", {"dmw.owner": "visible-ids"}),
        (
            "dmw.owner=gate dmw.gate-run=dmw-gate-0000abcd dmw.gate-started=1",
            {"dmw.owner": "gate", "dmw.gate-run": "dmw-gate-0000abcd", "dmw.gate-started": "1"},
        ),
    ],
)
def test_a_stack_carries_its_owner_or_the_gate_runs_labels(
    monkeypatch: pytest.MonkeyPatch, exported: str, expected: dict[str, str]
) -> None:
    monkeypatch.setenv("DMW_TEST_DOCKER_LABELS", exported)
    labels: list[dict[str, str]] = []

    def started(_docker: str, _stack: object, given: dict[str, str], _profile: object) -> str:
        labels.append(given)
        return "mongodb://127.0.0.1:1"

    monkeypatch.setattr(SEARCH, "start_disposable", started)
    monkeypatch.setattr(SEARCH, "_removed", lambda _stack: 0)
    monkeypatch.setattr(
        SEARCH.subprocess, "run", lambda *_a, **_k: subprocess.CompletedProcess([], 0)
    )
    assert SEARCH.main(["run", "--owner", "visible-ids", "dmw-visible-ids-x", "true"]) == 0
    assert labels == [expected]


# Spec: TR-256 (14 Dec): a test network never takes the app stack's fixed subnet, which a
# deploy rehearsal on the same host needs; the subnet is read from compose.yaml, not copied.
def test_test_networks_never_take_the_app_stacks_subnet() -> None:
    stack_subnet = ipaddress.ip_network(re.findall(r"subnet: (\S+)", _read("compose.yaml"))[0])
    for name in ("dmw-gate-0000abcd-net", "dmw-exchange-0000abcd", "dmw-install-test"):
        for attempt in range(SEARCH.SUBNET_ATTEMPTS):
            candidate = SEARCH.candidate_subnet(name, attempt)
            assert candidate.subnet_of(SEARCH.TEST_SUBNETS)
            assert not candidate.overlaps(stack_subnet), (name, attempt)


# Spec: TR-256: a test network takes a subnet no network on the host overlaps, a bounded number
# of tries, and names the networks in the way when it finds none.
@pytest.mark.parametrize("blocked", [1, 8])
def test_a_test_network_steps_past_taken_subnets_and_names_them(
    monkeypatch: pytest.MonkeyPatch, blocked: int
) -> None:
    stack = SEARCH.SearchStack.named("dmw-tr256-test")
    held = [
        f"dmw-other-{attempt} {SEARCH.candidate_subnet(stack.network, attempt)}"
        for attempt in range(blocked)
    ]
    created: list[list[str]] = []

    def docker(
        argv: list[str], _password: str | None = None, **_options: float
    ) -> subprocess.CompletedProcess[str]:
        match argv[1:3]:
            case ["network", "ls"]:
                return subprocess.CompletedProcess(argv, 0, "id1 id2\n", "")
            case ["network", "inspect"] if "--format" in argv:
                lines = ["bridge 172.17.0.0/16", "host", *held]
                return subprocess.CompletedProcess(argv, 0, "\n".join(lines) + "\n", "")
            case ["network", "create"]:
                created.append(argv)
        return subprocess.CompletedProcess(argv, 1 if argv[1:3] == ["network", "inspect"] else 0)

    monkeypatch.setattr(SEARCH, "_docker", docker)
    if blocked < SEARCH.SUBNET_ATTEMPTS:
        SEARCH.create_network("docker", stack, {"dmw.owner": "tr256-test"})
        (argv,) = created
        taken = SEARCH.candidate_subnet(stack.network, blocked)
        assert argv[argv.index("--subnet") + 1] == str(taken), "the first free candidate"
    else:
        with pytest.raises(SEARCH.SearchStackError, match=r"dmw-other-0.*dmw-other-7"):
            SEARCH.create_network("docker", stack, {"dmw.owner": "tr256-test"})
        assert created == []


# Spec (#303, 20 Dec 2026): another job may remove a network between the listing and the
# inspect ("network ... not found" failed a gate lane). A network that vanished is skipped and the
# others' subnets still count; one that fails to inspect while still listed fails as before.
@pytest.mark.parametrize("second", ["removed", "still listed"])
def test_a_network_removed_while_subnets_are_read_is_skipped(
    monkeypatch: pytest.MonkeyPatch, second: str
) -> None:
    stack = SEARCH.SearchStack.named("dmw-vanished-test")
    vanished = second == "removed"
    held = f"dmw-other {SEARCH.candidate_subnet(stack.network, 0)}"
    subnets = {"id1": "bridge 172.17.0.0/16", "id3": held}
    listings = iter(["id1 id2 id3\n", "id1 id3\n" if vanished else "id1 id2 id3\n"])
    created: list[list[str]] = []

    def docker(
        argv: list[str], _password: str | None = None, **_options: float
    ) -> subprocess.CompletedProcess[str]:
        match argv[1:3]:
            case ["network", "ls"]:
                return subprocess.CompletedProcess(argv, 0, next(listings), "")
            case ["network", "inspect"] if "--format" in argv:
                names = argv[argv.index("--format") + 2 :]
                if "id2" in names:
                    return subprocess.CompletedProcess(argv, 1, "", "network id2 not found")
                return subprocess.CompletedProcess(
                    argv, 0, "".join(f"{subnets[name]}\n" for name in names), ""
                )
            case ["network", "create"]:
                created.append(argv)
        return subprocess.CompletedProcess(argv, 1 if argv[1:3] == ["network", "inspect"] else 0)

    monkeypatch.setattr(SEARCH, "_docker", docker)
    if vanished:
        SEARCH.create_network("docker", stack, {"dmw.owner": "vanished-test"})
        (argv,) = created
        free = SEARCH.candidate_subnet(stack.network, 1)
        assert argv[argv.index("--subnet") + 1] == str(free), "id3's subnet still counts"
    else:
        with pytest.raises(SEARCH.SearchStackError, match="network id2 not found"):
            SEARCH.create_network("docker", stack, {"dmw.owner": "vanished-test"})
        assert created == []
