"""Rehearse a deploy as one fleet job on a sandbox host (docs/deploy.md, D-12).

`submit` queues a sandbox job, ranked as a sandbox walk is (sandbox_runner.job.ranked), that
declares its containers (REHEARSAL_CAPS, the fleet's F61). Its one step, `hold`, writes an
installation for `localhost` with Caddy's own CA on the host's loopback. With `--from OLD` it
proves the deploy's stored data on a disposable copy: OLD's stack starts, a world is staged on
it (`--stage MODULE`, OLD's own `staged-over-api:` world, else Ada and Konrad), it stops with its
volumes kept, the commit's stack starts on them, and every person staged must sign in. Then it
holds the stack for `--hours` or until `fleet cancel`, sampling each container's memory, and
takes it down with its volumes and built images on every way out. Its results: summary.json,
ready.json, Caddy's root certificate, the staged people (seed/) and the logs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import ssl
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

import deploy_installation
import deploy_setup
from gate_runner import fleet
from gate_runner.common import capture, run, tool
from sandbox_runner import SandboxError, accounts, seeds
from sandbox_runner import job as sandbox_job
from sandbox_runner.job_body import JobStopped, new_summary, run_step, stop_at
from sandbox_runner.stack import own_environment

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
OWNER_LABEL: Final = "deploy-rehearse"
SAMPLE_SECONDS: Final = 30
DEFAULT_HTTP_PORT: Final = 18080
DEFAULT_HTTPS_PORT: Final = 18443
CADDY_ROOT: Final = "/data/caddy/pki/authorities/local/root.crt"
CERTIFICATE_FILE: Final = "caddy-root.crt"
SUMMARY_FILE: Final = "summary.json"


@dataclass(frozen=True, slots=True)
class Caps:
    """A container's limits: compose's mem_limit and cpus, and the job's declaration of them."""

    memory_mib: int
    cpus: float


# Each service's caps, which the job declares and its overrides set. The memory is the
# production files' mem_limit (mongot's is compose.yaml's), checked against the rehearsed
# commit's (_overrides); the CPUs and mongo-setup's caps are the rehearsal's own: the fleet's
# watch matches every container it sees, a one-shot too, by both (the fleet owner, 31 Oct).
REHEARSAL_CAPS: Final[Mapping[str, Caps]] = {
    "web": Caps(256, 1),
    "server": Caps(2048, 2),
    "mongo": Caps(3072, 2),
    "mongo-setup": Caps(256, 0.5),
    "mongot": Caps(1024, 2),
    "caddy": Caps(256, 0.5),
}
# The step's own share beside its declared containers: the image builds, which run in Docker's
# daemon where no limit holds them, a stage's `uv sync` and world, and the step itself. Before
# the move to the fleet's sandbox hosts the job asked 9 GB for the containers' 6.5 GB of limits
# and the builds (dry run of 28 Oct, D-11); the declared caps are 6.75 GB.
OWN_RAM_GB: Final = 3
CORES: Final = 4
# What the job is expected to hold its host, its hold apart: 1.5 x the longest of seven measured
# rehearsals on one stack (2.4 to 5.9 min, 30-31 Oct). With `--from` it builds and starts two
# stacks and stages a world: unmeasured, about twice that.
EXPECTED_MINUTES: Final = 9
EXPECTED_MINUTES_FROM: Final = 20
# The step's deadline before its hold: the stacks' builds and starts and the stage (unmeasured).
SETUP_MINUTES: Final = 45
PRIORITY: Final = 500
_MEMORY: Final = re.compile(r"^\s*([0-9.]+)\s*([KMG]i?B)")
_UNITS: Final = {"KiB": 1 / 1024, "KB": 1 / 1024, "MiB": 1, "MB": 1, "GiB": 1024, "GB": 1024}


def _say(text: str) -> None:
    print(text, flush=True)  # noqa: T201 - a command's answer, the job's log


def declared() -> list[dict[str, str | float]]:
    """The containers a rehearsal declares to the fleet (its F61)."""
    return [
        {"name": name, "memory_gb": caps.memory_mib / 1024, "cpus": caps.cpus}
        for name, caps in REHEARSAL_CAPS.items()
    ]


# ---------------------------------------------------------------- submit


def submit(arguments: argparse.Namespace) -> int:
    cli = fleet.fleet_cli()
    if cli is None:
        _say("No fleet CLI: set FLEET_CLI or put `fleet` on PATH.")
        return 1
    if not os.environ.get("FLEET_OWNER"):
        _say("Set FLEET_OWNER to your own thread (fleet-jobs skill): the hold is yours to end.")
        return 1
    if arguments.stage and not arguments.from_commit:
        _say("--stage stages a world on the old stack: name its commit with --from.")
        return 1
    tool_commit = _resolved("HEAD")
    commit = _resolved(arguments.commit)
    old = _resolved(arguments.from_commit) if arguments.from_commit else None
    name = arguments.name or f"dmw-rehearse-{commit[:8]}"
    hold = [
        "scripts/deploy_rehearse.py", "hold",
        "--name", name,
        "--commit", commit,
        "--hold-minutes", str(round(arguments.hours * 60)),
        "--http-port", str(arguments.http_port),
        "--https-port", str(arguments.https_port),
        *(["--from", old] if old else []),
        *(["--stage", arguments.stage] if arguments.stage else []),
    ]  # fmt: skip
    repository = REPOSITORY_ROOT.as_posix()
    inputs: list[dict[str, object]] = [
        {"name": "checkout", "source": {"git": repository, "rev": tool_commit}}
    ]
    for input_name, revision in ((sandbox_job.APP_INPUT, commit), ("old", old)):
        if revision is not None and revision != tool_commit:
            inputs.append({"name": input_name, "source": {"git": repository, "rev": revision}})
    containers = declared()
    reason = f"a production rehearsal of {commit[:12]} (`just deploy-rehearse`)"
    spec: dict[str, object] = {
        "id": f"{name}-{secrets.token_hex(2)}",
        "spec": fleet.DECLARED_CONTAINERS_SPEC,
        "containers": containers,
        "group": fleet.GROUP,
        **sandbox_job.ranked(arguments.decides, reason),
        "priority": PRIORITY,
        "est_min": EXPECTED_MINUTES_FROM if old else EXPECTED_MINUTES,
        "steps": [["sh", "-c", fleet.LINUX_STEP, "rehearse", *hold]],
        "requires": {
            "os": "linux",
            "has": ["docker-build"],
            "cores": CORES,
            "ram_gb": fleet.holding(OWN_RAM_GB, containers),
        },
        "inputs": inputs,
        "owner": os.environ["FLEET_OWNER"],
    }
    job_id = fleet.submit(cli, spec)
    if job_id is None:
        _say("The fleet's coordinator can't be reached; nothing was submitted.")
        return 1
    proof = f", on the stored data of {old[:12]}" if old else ""
    _say(f"Submitted {job_id}: {commit[:12]}{proof}, held {arguments.hours:g} h once it is up.")
    port = arguments.https_port
    _say(f"Reach it at https://localhost:{port} after `{_forward(job_id, port)}`.")
    _say(f"End it early: `fleet cancel {job_id}`. Its results: `fleet results {job_id} --to DIR`.")
    return 0


def _forward(job: str, port: int) -> str:
    """The held stack's https port forwarded to the same port here: its origin holds on both."""
    return f"fleet forward {job} {port} --local {port}"


def _resolved(revision: str) -> str:
    verify = [tool("git"), "rev-parse", "--verify", f"{revision}^{{commit}}"]
    return run(verify, REPOSITORY_ROOT, quiet=True).strip()


# ---------------------------------------------------------------- hold (the job's step)


@dataclass(slots=True)
class Rehearsal:
    """The rehearsal's one installation, and the compose command line of the stack on it."""

    installation: deploy_installation.Installation
    logs: Path
    ports: tuple[int, int]
    compose: list[str] = field(default_factory=list)

    def up(self, tree: Path, phase: str) -> dict[str, object]:
        """`tree`'s production stack on the installation's volumes, built, healthy, and every
        container labelled with the job and capped as it declares."""
        compose = self.installation.compose(tree)
        self.compose = [*compose, "--file", str(_overrides(compose, tree, self.ports))]
        started = time.monotonic()
        command = [*self.compose, "up", "--build", "--detach", "--wait"]
        up = _logged(command, self.logs, f"{phase}-up")
        if up != 0:
            message = f"the {phase} stack didn't start (compose exit {up}); see logs/{phase}-up.log"
            raise SandboxError(message)
        return {"up_seconds": round(time.monotonic() - started)}

    def down(self, phase: str, *, volumes: bool) -> int:
        """The stack's containers and built images gone, and its volumes too with `volumes`;
        compose's exit code."""
        if not self.compose:
            return 0
        removed = ["--rmi", "local", *(["--volumes"] if volumes else [])]
        command = [*self.compose, "down", "--remove-orphans", *removed]
        code = _logged(command, self.logs, f"{phase}-down")
        self.compose = []
        return code

    def trust_caddy(self, results: Path) -> Path:
        """Caddy's root certificate in the results, and trusted by this step's requests."""
        certificate = results / CERTIFICATE_FILE
        copy = [*self.compose, "cp", f"caddy:{CADDY_ROOT}", str(certificate)]
        if _logged(copy, self.logs, "certificate") != 0:
            message = "Caddy's root certificate couldn't be copied; see logs/certificate.log"
            raise SandboxError(message)
        context = ssl.create_default_context(cafile=str(certificate))
        urllib.request.install_opener(
            urllib.request.build_opener(urllib.request.HTTPSHandler(context=context))
        )
        return certificate


def hold(arguments: argparse.Namespace) -> int:
    results = Path(os.environ["FLEET_OUT"])
    logs = results / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    summary = new_summary(arguments.commit) | {"from": arguments.from_commit}

    def body() -> str:
        # In the job's folder beside its checkout, which the fleet removes once the job ends.
        with tempfile.TemporaryDirectory(dir=REPOSITORY_ROOT.parent, prefix="rehearsal-") as work:
            folder = Path(work)
            installation = deploy_installation.Installation(folder / "install")
            ports = (arguments.http_port, arguments.https_port)
            rehearsal = Rehearsal(installation, logs, ports)
            try:
                outcome = _rehearse(rehearsal, arguments, folder, results, summary)
            finally:
                summary["down_exit"] = rehearsal.down("end", volumes=True)
            if summary["down_exit"] != 0:
                message = "the stack didn't go down; see logs/end-down.log"
                raise SandboxError(message)
            return outcome

    return run_step(results / SUMMARY_FILE, summary, SETUP_MINUTES, body)


def _rehearse(
    rehearsal: Rehearsal,
    arguments: argparse.Namespace,
    folder: Path,
    results: Path,
    summary: dict[str, object],
) -> str:
    """The rehearsal's phases on its installation; its outcome."""
    installation = rehearsal.installation
    configure = [
        "--directory", str(installation.directory), "configure", "localhost", "internal",
        "--name", arguments.name,
        "--http-port", str(arguments.http_port), "--https-port", str(arguments.https_port),
    ]  # fmt: skip
    if deploy_setup.main(configure) != 0:
        message = "deploy_setup.py configure failed; see the job's log"
        raise SandboxError(message)
    if arguments.from_commit:
        old = _tree(arguments.from_commit, folder / "old")
        summary["old"] = rehearsal.up(old, "old")
        certificate = rehearsal.trust_caddy(results)
        _stage(installation, arguments.stage, old, results, certificate)
        if rehearsal.down("old", volumes=False) != 0:
            message = "the old stack didn't stop; see logs/old-down.log"
            raise SandboxError(message)
    summary["new"] = rehearsal.up(_tree(arguments.commit, folder / "new"), "new")
    rehearsal.trust_caddy(results)
    if arguments.from_commit:
        summary["signed_in"] = _signed_in(installation, results / "seed")
    job = os.environ.get("FLEET_JOB", "")
    ready = {
        "origin": installation.origin(),
        "certificate": CERTIFICATE_FILE,
        "job": job,
        "forward": _forward(job, arguments.https_port),
    }
    ready_text = json.dumps(ready, indent=2)  # noqa: TID251 - bare Python, as gate_runner.fleet
    (results / "ready.json").write_text(ready_text + "\n", encoding="utf-8")
    _say(f"READY at {installation.origin()} on this host")
    peaks: dict[str, float] = {}
    summary["peak_mib"] = peaks
    _sample(job, peaks)
    if arguments.hold_minutes == 0:
        return "passed"
    stop_at(arguments.hold_minutes)
    held_since = time.monotonic()
    try:
        while True:
            time.sleep(SAMPLE_SECONDS)  # a signal ends the sleep with JobStopped
            _sample(job, peaks)
    except JobStopped as stopped:
        summary["held_seconds"] = round(time.monotonic() - held_since)
        summary["ended_by"] = str(stopped)
    return "held"


def _tree(commit: str, folder: Path) -> Path:
    """`commit`'s files, as git archives them (the gate's snapshot does the same), from the job's
    checkout, whose repository the fleet staged every git input into."""
    folder.mkdir(parents=True)
    with subprocess.Popen(
        [tool("git"), "archive", "--format=tar", commit],
        cwd=REPOSITORY_ROOT,
        stdout=subprocess.PIPE,
    ) as archive:
        assert archive.stdout is not None
        with tarfile.open(fileobj=archive.stdout, mode="r|") as files:
            files.extractall(folder, filter="data")
    if archive.returncode != 0:
        message = f"git archive {commit[:12]} failed ({archive.returncode})"
        raise SandboxError(message)
    return folder


def _overrides(compose: list[str], tree: Path, ports: tuple[int, int]) -> Path:
    """A compose file over the tree's own that labels every service with the job, so the fleet
    can prove they're its; caps each as the job declares (REHEARSAL_CAPS), refusing a commit whose
    own limits differ, so the rehearsal never runs other limits than the deploy; and publishes
    Caddy on the host's loopback alone: a rehearsal is no server."""
    configured = capture([*compose, "config", "--format", "json"])
    if configured.returncode != 0:
        message = f"compose can't read {tree.name}'s files: {configured.stderr.strip()[:600]}"
        raise SandboxError(message)
    services: dict[str, dict[str, object]] = json.loads(configured.stdout)["services"]
    problems = [
        problem for name, service in services.items() for problem in _differs(name, service)
    ]
    if problems:
        message = f"{tree.name}'s compose files and REHEARSAL_CAPS differ: {'; '.join(problems)}"
        raise SandboxError(message)
    job = os.environ.get("FLEET_JOB", "")
    http_port, https_port = ports
    lines = ["services:"]
    for name in services:
        caps = REHEARSAL_CAPS[name]
        lines += [
            f"  {name}:",
            "    labels:",
            f'      fleet.job: "{job}"',
            f"      dmw.owner: {OWNER_LABEL}",
            f"    mem_limit: {caps.memory_mib}m",
            f"    cpus: {caps.cpus}",
        ]
        if name == "caddy":
            lines += [
                "    ports: !override",
                f'      - "127.0.0.1:{http_port}:80"',
                f'      - "127.0.0.1:{https_port}:443"',
                f'      - "127.0.0.1:{https_port}:443/udp"',
            ]
    path = tree.parent / f"{tree.name}-overrides.yml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _differs(name: str, service: Mapping[str, object]) -> list[str]:
    """How a service's own limits differ from its REHEARSAL_CAPS."""
    caps = REHEARSAL_CAPS.get(name)
    if caps is None:
        return [f"{name} has no caps"]
    problems = []
    memory = service.get("mem_limit")
    if memory is not None and float(str(memory)) != caps.memory_mib * 2**20:
        problems.append(f"{name}'s mem_limit is {memory} bytes, not {caps.memory_mib} MiB")
    cpus = service.get("cpus")
    if cpus is not None and float(str(cpus)) != caps.cpus:
        problems.append(f"{name}'s cpus is {cpus}, not {caps.cpus}")
    return problems


def _logged(command: list[str], logs: Path, name: str) -> int:
    with (logs / f"{name}.log").open("w", encoding="utf-8") as output:
        return subprocess.run(
            command, stdout=output, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, check=False
        ).returncode


def _stage(
    installation: deploy_installation.Installation,
    module: str | None,
    tree: Path,
    results: Path,
    certificate: Path,
) -> None:
    """A world on the old stack, its people in results/seed/accounts.json: the old commit's own
    `staged-over-api:` world (seeds.StagedSeed's contract), or else Ada and Konrad."""
    seed_files = results / "seed"
    seed_files.mkdir()
    origin, token = installation.origin(), deploy_setup.setup_token(installation)
    if module is None:
        people = accounts.create(origin, token)
        (seed_files / seeds.ACCOUNTS_FILE).write_text(people.to_json(), encoding="utf-8")
        return
    run([tool("uv"), "sync", "--directory", "server", "--locked"], tree)
    staged = seeds.StagedSeed(name=f"staged-over-api:{module}", module=module, over_api=True)
    environment = {
        **own_environment(),
        "SANDBOX_ORIGIN": origin,
        "SANDBOX_SETUP_TOKEN": token,
        seeds.SEED_OUT_VARIABLE: str(seed_files),
        # The world's requests trust Caddy's authority alone; nothing else is asked of it.
        "SSL_CERT_FILE": str(certificate),
    }
    seeds.run_seed_command(staged.command, tree, results / "logs", environment, None)
    if not (seed_files / seeds.ACCOUNTS_FILE).is_file():
        message = f"{module} wrote no {seeds.ACCOUNTS_FILE}; see logs/seed.log"
        raise SandboxError(message)


def _signed_in(installation: deploy_installation.Installation, seed_files: Path) -> list[str]:
    """Every person staged on the old stack, signed in on the new one; their roles."""
    people = json.loads((seed_files / seeds.ACCOUNTS_FILE).read_text(encoding="utf-8"))
    for role, person in people.items():
        account = accounts.Account(person["email"], person["name"], person["password"])
        try:
            accounts.session_token(installation.origin(), account)
        except SandboxError as error:
            message = f"{role}, staged on the old stack, can't sign in on the new one: {error}"
            raise SandboxError(message) from error
    return sorted(people)


def _sample(job: str, peaks: dict[str, float]) -> None:
    """Each of the job's containers' memory now, into its peak (MiB)."""
    listed = ["docker", "ps", "--filter", f"label=fleet.job={job}", "--format", "{{.Names}}"]
    names = capture(listed).stdout.split()
    usage = ["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}", *names]
    for line in capture(usage).stdout.splitlines() if names else []:
        name, _, used = line.partition(" ")
        if match := _MEMORY.match(used):
            peaks[name] = max(peaks.get(name, 0.0), float(match[1]) * _UNITS[match[2]])


# ---------------------------------------------------------------- command line


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    if arguments.command == "submit":
        return submit(arguments)
    return hold(arguments)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("submit", "hold"):
        sub = commands.add_parser(command)
        sub.add_argument("--http-port", type=int, default=DEFAULT_HTTP_PORT)
        sub.add_argument("--https-port", type=int, default=DEFAULT_HTTPS_PORT)
        old = "start on the volumes of OLD's stack, a world staged on it"
        sub.add_argument("--from", dest="from_commit", metavar="OLD", help=old)
        world = "with --from: OLD's own staged-over-api world (else Ada and Konrad)"
        sub.add_argument("--stage", type=_module, metavar="MODULE", help=world)
        if command == "submit":
            sub.add_argument("commit", nargs="?", default="HEAD")
            sub.add_argument("--hours", type=float, default=2.0, help="the hold; 0: none")
            sub.add_argument("--name", help="the rehearsal's name (default dmw-rehearse-<commit>)")
            decides = "the deploy that waits on this rehearsal: it ranks with merge gates"
            sub.add_argument("--decides", type=_decision, metavar="TEXT", help=decides)
        else:
            sub.add_argument("--commit", required=True)
            sub.add_argument("--name", required=True)
            sub.add_argument("--hold-minutes", type=int, required=True)
    return parser


def _module(text: str) -> str:
    if not seeds.MODULE.fullmatch(text):
        message = f"{text!r} is no Python module name, such as tests.e2e.permissions_world"
        raise argparse.ArgumentTypeError(message)
    return text


def _decision(text: str) -> str:
    if not text.strip():
        message = "--decides names the deploy that waits on this rehearsal"
        raise argparse.ArgumentTypeError(message)
    return text.strip()


if __name__ == "__main__":
    sys.exit(main())
