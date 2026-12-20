"""A deploy rehearsal's stack on its fleet host (scripts/deploy_rehearse.py, docs/deploy.md D-12).

One installation, and on it one commit's production stack at a time, from that commit's own
files: its compose files and images, and its own `deploy_setup.py` writing and checking the
installation, as a deploy of that commit would. Every container, volume and network is labelled
with the fleet job and the rehearsal as its owner (`labels`), and every image it builds with the
owner alone (`image_labels`); every container is capped as the job declares (REHEARSAL_CAPS, the
fleet's F61); Caddy is published on the host's loopback alone. Its end removes what still carries
both labels after compose's own down, which a cancel can cut. Standard library only, as the
deploy scripts.
"""

from __future__ import annotations

import json
import os
import re
import ssl
import subprocess
import sys
import tarfile
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final

from docker_command import COMMAND_SECONDS, run_docker
from docker_labels import owned
from gate_runner.common import tool
from gate_runner.runs import labelled, remove_labelled
from sandbox_runner import SandboxError
from sandbox_runner.job_body import ignore_stops

if TYPE_CHECKING:
    from collections.abc import Mapping

    import deploy_installation

REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
OWNER_LABEL: Final = "deploy-rehearse"
FLEET_JOB_LABEL: Final = "fleet.job"
CADDY_ROOT: Final = "/data/caddy/pki/authorities/local/root.crt"
CERTIFICATE_FILE: Final = "caddy-root.crt"
# A cancel signals the step's processes twice, its process group and then the job's slice (the
# fleet's host agent, posix.stop): each can cut one docker call of the end's removal, so a pass
# after both meets neither.
CANCEL_SIGNALS: Final = 2
END_PASSES: Final = CANCEL_SIGNALS + 1
# A stack's start, its images built and every container healthy, and its stop with its volumes
# and built images: whole rehearsals took 2.4 to 5.9 min on one stack (30-31 Oct), so a start
# gets about three times that and a stop a few minutes. Past either, Docker didn't answer
# (docker_command), and the step ends with that cause instead of at its deadline.
UP_SECONDS: Final = 1200
DOWN_SECONDS: Final = 300
_MEMORY: Final = re.compile(r"^\s*([0-9.]+)\s*([KMG]i?B)")
_UNITS: Final = {"KiB": 1 / 1024, "KB": 1 / 1024, "MiB": 1, "MB": 1, "GiB": 1024, "GB": 1024}


@dataclass(frozen=True, slots=True)
class Caps:
    """A container's limits: compose's mem_limit and cpus, and the job's declaration of them."""

    memory_mib: int
    cpus: float


# Each service's caps, which the job declares and its overrides set. The memory is the
# production files' mem_limit (mongot's is compose.yaml's), checked against the rehearsed
# commit's (_overrides), as are mongot's CPUs. The other CPUs and mongo-setup's memory are the
# rehearsal's own: the fleet's watch matches every container it sees, a one-shot too, by both
# (the fleet owner, 31 Oct), and the declared CPUs must fit within the job's cores.
REHEARSAL_CAPS: Final[Mapping[str, Caps]] = {
    "web": Caps(256, 0.5),
    "server": Caps(2048, 1),
    "mongo": Caps(3072, 1),
    "mongo-setup": Caps(256, 0.25),
    "mongot": Caps(1024, 2),
    "caddy": Caps(256, 0.25),
}


def declared(*, without: tuple[str, ...] = ()) -> list[dict[str, str | float]]:
    """The containers a rehearsal declares to the fleet (its F61), but those it doesn't start."""
    return [
        {"name": name, "memory_gb": caps.memory_mib / 1024, "cpus": caps.cpus}
        for name, caps in REHEARSAL_CAPS.items()
        if name not in without
    ]


def labels() -> dict[str, str]:
    """What the rehearsal labels its containers, volumes and networks with: its fleet job, so the
    fleet's watch knows them and its Docker sweep removes what a killed step left, and itself as
    their owner. Its end removes only what carries both."""
    job = os.environ.get("FLEET_JOB", "")
    if not job:
        message = "the rehearsal runs as a fleet job: FLEET_JOB names what it makes"
        raise SandboxError(message)
    return {FLEET_JOB_LABEL: job, **owned(OWNER_LABEL)}


def image_labels() -> dict[str, str]:
    """What the images it builds carry: `labels` without the job, whatever exported it. A container
    inherits its image's labels, so a later job's container from one would carry this job and the
    fleet would sweep it as this job's leftover (fleet-jobs skill, "Docker"; F126)."""
    return {key: value for key, value in labels().items() if key != FLEET_JOB_LABEL}


@dataclass(frozen=True, slots=True)
class Ended:
    """The stack's end: compose's down's exit code, and what still carries the rehearsal's
    labels after it and the removal by them (kind, ID); nothing, when it all went."""

    down_exit: int
    left: tuple[tuple[str, str], ...]


@dataclass(slots=True)
class RehearsalStack:
    """The rehearsal's one installation, and the compose command line of the stack on it."""

    installation: deploy_installation.Installation
    logs: Path
    ports: tuple[int, int]
    compose: list[str] = field(default_factory=list)

    def setup(self, tree: Path, command: str, *options: str) -> None:
        """The tree's own `deploy_setup.py COMMAND` on the installation."""
        script = tree / "scripts" / "deploy_setup.py"
        argv = [sys.executable, str(script), "--directory", str(self.installation.directory)]
        log = f"{tree.name}-{command}"
        if logged([*argv, command, *options], self.logs, log, seconds=COMMAND_SECONDS) != 0:
            message = f"{tree.name}'s deploy_setup.py {command} failed; see logs/{log}.log"
            raise SandboxError(message)

    def up(self, tree: Path) -> dict[str, object]:
        """`tree`'s production stack on the installation's volumes, built, healthy, and every
        container labelled with the job and capped as it declares."""
        compose = self.installation.compose(tree)
        http_port, https_port = self.ports
        caddy = [f"127.0.0.1:{http_port}:80", f"127.0.0.1:{https_port}:443"]
        published = {"caddy": [*caddy, f"127.0.0.1:{https_port}:443/udp"]}
        self.compose = [*compose, "--file", str(overrides(compose, tree, published))]
        started = time.monotonic()
        command = [*self.compose, "up", "--build", "--detach", "--wait"]
        if (up := logged(command, self.logs, f"{tree.name}-up", seconds=UP_SECONDS)) != 0:
            message = f"{tree.name}'s stack didn't start (exit {up}); see logs/{tree.name}-up.log"
            raise SandboxError(message)
        return {"up_seconds": round(time.monotonic() - started)}

    def down(self, log: str, *, volumes: bool) -> int:
        """The stack's containers and built images gone, and its volumes too with `volumes`;
        compose's exit code. The command line stays, so the last down removes the volumes an
        earlier one kept, whether or not the next stack started."""
        if not self.compose:
            return 0
        removed = ["--rmi", "local", *(["--volumes"] if volumes else [])]
        down = [*self.compose, "down", "--remove-orphans", *removed]
        return logged(down, self.logs, log, seconds=DOWN_SECONDS)

    def end(self) -> Ended:
        """The stack gone on every way out, its caller ignoring stops: compose's down with its
        volumes and built images, then the containers, volumes and networks that still carry the
        rehearsal's labels, kind by kind, should that down have been cut or failed, again while a
        removal failed (END_PASSES); what is left after them. A built image a cut down left stays
        as the host's cache, as the fleet keeps images. The removals' errors are in
        logs/end-down.log. The server's own log goes to logs/end-server.log first, while its
        container still exists: a failure only the server logs, such as the DMW library's install
        at start, is otherwise gone with the stack. Each call has its deadline (docker_command): a
        Docker that doesn't answer ends the end at once with that cause, and the fleet's sweep
        takes what carries the job's label once the job leaves the host."""
        self.keep_server_log("end-server")
        down_exit = self.down("end-down", volumes=True)
        owned_labels = labels()
        for _ in range(END_PASSES):
            errors = remove_labelled("docker", owned_labels)
            if not errors:
                break
            with (self.logs / "end-down.log").open("a", encoding="utf-8") as log:
                log.write("".join(f"{error}\n" for error in errors))
        return Ended(down_exit, labelled("docker", owned_labels))

    def keep_server_log(self, name: str) -> None:
        """The running stack's server log in logs/NAME.log, while its container exists."""
        if self.compose:
            server_log = [*self.compose, "logs", "--no-color", "--timestamps", "server"]
            logged(server_log, self.logs, name, seconds=COMMAND_SECONDS)

    def finish(self, summary: dict[str, object]) -> None:
        """The step's end, whatever ended it: from here a cancel cuts nothing; the stack goes
        (`end`), its down's exit code goes into `summary`, and a stack left up is the failure."""
        ignore_stops()
        ended = self.end()
        summary["down_exit"] = ended.down_exit
        if ended.left:
            left = ", ".join(f"{kind} {identifier}" for kind, identifier in ended.left)
            message = f"the stack didn't go down: {left}"
            raise SandboxError(message)

    def trust_caddy(self, results: Path) -> Path:
        """Caddy's root certificate in the results, and trusted by this step's requests."""
        certificate = results / CERTIFICATE_FILE
        copy = [*self.compose, "cp", f"caddy:{CADDY_ROOT}", str(certificate)]
        if logged(copy, self.logs, "certificate", seconds=COMMAND_SECONDS) != 0:
            message = "Caddy's root certificate couldn't be copied; see logs/certificate.log"
            raise SandboxError(message)
        context = ssl.create_default_context(cafile=str(certificate))
        urllib.request.install_opener(
            urllib.request.build_opener(urllib.request.HTTPSHandler(context=context))
        )
        return certificate


def tree(commit: str, folder: Path) -> Path:
    """`commit`'s files, as git archives them (the gate's snapshot does the same), from the job's
    checkout, whose repository the fleet staged it into with the commits it carries
    (gate_runner.checkout_commit)."""
    folder.mkdir(parents=True)
    git_archive = [tool("git"), "archive", "--format=tar", commit]
    with subprocess.Popen(git_archive, cwd=REPOSITORY_ROOT, stdout=subprocess.PIPE) as archive:
        assert archive.stdout is not None
        with tarfile.open(fileobj=archive.stdout, mode="r|") as files:
            files.extractall(folder, filter="data")
    if archive.returncode != 0:
        message = f"git archive {commit[:12]} failed ({archive.returncode})"
        raise SandboxError(message)
    return folder


def overrides(compose: list[str], tree: Path, published: Mapping[str, list[str]]) -> Path:
    """A compose file over the tree's own that labels every service, volume and network it makes
    with the rehearsal's labels, so the fleet can prove the containers are its job's and the end
    and the fleet's sweep find them all, and every image it builds with the owner alone
    (image_labels); caps each service as the job declares (REHEARSAL_CAPS),
    refusing a commit whose own limits differ, so the rehearsal never runs other limits than the
    deploy; and publishes only the `published` ports, given per service on the host's loopback:
    a rehearsal is no server."""
    configured = run_docker([*compose, "config", "--format", "json"])
    if configured.returncode != 0:
        message = f"compose can't read {tree.name}'s files: {configured.stderr.strip()[:600]}"
        raise SandboxError(message)
    files: dict[str, dict[str, dict[str, object]]] = json.loads(configured.stdout)
    services = files["services"]
    problems = [
        problem for name, service in services.items() for problem in _differs(name, service)
    ]
    if problems:
        message = f"{tree.name}'s compose files and REHEARSAL_CAPS differ: {'; '.join(problems)}"
        raise SandboxError(message)
    owned_labels = [f'{key}: "{value}"' for key, value in labels().items()]
    built_labels = [f'{key}: "{value}"' for key, value in image_labels().items()]
    lines = ["services:"]
    for name, service in services.items():
        caps = REHEARSAL_CAPS[name]
        lines += [f"  {name}:", "    labels:", *(f"      {label}" for label in owned_labels)]
        lines += [f"    mem_limit: {caps.memory_mib}m", f"    cpus: {caps.cpus}"]
        # The images it builds carry their owner, never the job: a container inherits its
        # image's labels, and the fleet's Docker sweep removes the containers, networks and
        # volumes a job no longer on the host left with its fleet.job. Images are never swept.
        if "build" in service:
            lines += ["    build:", "      labels:", *(f"        {label}" for label in built_labels)]
        if name in published:
            lines += ["    ports: !override", *(f'      - "{port}"' for port in published[name])]
    # The volumes and networks it makes, not one another stack made (external).
    for section in ("volumes", "networks"):
        made = [name for name, entry in files.get(section, {}).items() if not entry.get("external")]
        if made:
            lines.append(f"{section}:")
        for name in made:
            lines += [f"  {name}:", "    labels:", *(f"      {label}" for label in owned_labels)]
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


def logged(command: list[str], logs: Path, name: str, *, seconds: float) -> int:
    """The command's exit code, its output in logs/NAME.log: a compose command, or a deploy
    script that drives compose, within `seconds` (docker_command)."""
    with (logs / f"{name}.log").open("w", encoding="utf-8") as output:
        ran = run_docker(command, seconds=seconds, stdout=output, stderr=subprocess.STDOUT)
        return ran.returncode


def sample(job: str, peaks: dict[str, float]) -> None:
    """Each of the job's containers' memory now, into its peak (MiB)."""
    listed = ["docker", "ps", "--filter", f"label=fleet.job={job}", "--format", "{{.Names}}"]
    names = run_docker(listed).stdout.split()
    usage = ["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}", *names]
    for line in run_docker(usage).stdout.splitlines() if names else []:
        name, _, used = line.partition(" ")
        if match := _MEMORY.match(used):
            peaks[name] = max(peaks.get(name, 0.0), float(match[1]) * _UNITS[match[2]])
