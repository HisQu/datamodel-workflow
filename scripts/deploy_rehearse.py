"""Rehearse a deploy as one fleet job on a sandbox host (docs/deploy.md, D-12).

`submit` queues a sandbox job, ranked as a sandbox walk is (sandbox_runner.job.ranked), that
declares its containers (deploy_rehearsal_stack.REHEARSAL_CAPS, the fleet's F61). Its one step,
`hold`, writes an installation for `localhost` with Caddy's own CA on the host's loopback, with
the first stack's own `deploy_setup.py`. With `--from OLD` it proves the deploy on a disposable
copy of the deployed shape: OLD's stack starts, a world is staged on it (`--stage MODULE`, OLD's
own `staged-over-api:` world, else deploy_rehearsal_world's people and Runs, and
deploy_rehearsal_library's projects, which OLD's restart offers the DMW library), and it stops
with its volumes kept; the commit's own `deploy_setup.py check` passes on OLD's installation, and
its stack starts on those volumes. Its `recover` must then have written in its shape every
Thread and turn record OLD stored in an older one (deploy_rehearsal_world.STORED_KINDS), none
may be left in an older one, each staged Run's list line must equal its overview, every person
staged must sign in, and each library project must pin the latest DMW library with no offer
waiting and the update recorded, and a corpus OLD searched must answer at once on the new stack
and find within a bound, nobody's search preparing its index (deploy_rehearsal_search; all in
logs/check.log). Then it holds the stack for `--hours` or until `fleet cancel`, sampling each
container's memory, and takes it down with its volumes and built images on every way out. Its
results: summary.json, ready.json, Caddy's root certificate, the staged people and Runs (seed/)
and the logs.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import secrets
import sys
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

import deploy_installation
import deploy_rehearsal_clone as clone
import deploy_rehearsal_imports as imports
import deploy_rehearsal_library as library
import deploy_rehearsal_rules as rules
import deploy_rehearsal_search as search
import deploy_rehearsal_world as world
import deploy_setup
from deploy_rehearsal_stack import CERTIFICATE_FILE, RehearsalStack, declared, sample, tree
from gate_runner import checkout_commit, fleet
from gate_runner.common import run, tool
from sandbox_runner import SandboxError, accounts, seeds
from sandbox_runner import job as sandbox_job
from sandbox_runner.job_body import JobStopped, new_summary, run_step, stop_at
from sandbox_runner.stack import own_environment

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
SAMPLE_SECONDS: Final = 30
DEFAULT_HTTP_PORT: Final = 18080
DEFAULT_HTTPS_PORT: Final = 18443
SUMMARY_FILE: Final = "summary.json"
CHECK_LOG: Final = "check.log"
# The step's own share beside its declared containers: the image builds, which run in Docker's
# daemon where no limit holds them, a stage's `uv sync` and world, and the step itself. Before
# the move to the fleet's sandbox hosts the job asked 9 GB for the containers' 6.5 GB of limits
# and the builds (dry run of 28 Oct, D-11); the declared caps are 6.75 GB.
OWN_RAM_GB: Final = 3
# The step's own core beside its declared containers' CPUs, which the fleet places within the
# job's cores (the fleet refused 8 declared CPUs under 4 cores, 31 Oct). The builds run while no
# container of the job does.
OWN_CORES: Final = 1
# What the job is expected to hold its host, its hold apart: 1.5 x the longest of seven measured
# rehearsals on one stack (2.4 to 5.9 min, 30-31 Oct). With `--from` it builds and starts two
# stacks and stages a world: unmeasured, about twice that.
EXPECTED_MINUTES: Final = 9
EXPECTED_MINUTES_FROM: Final = 20
# The step's deadline before its hold: the stacks' builds and starts and the stage (unmeasured).
SETUP_MINUTES: Final = 45
PRIORITY: Final = 500


def _say(text: str) -> None:
    print(text, flush=True)  # noqa: T201 - a command's answer, the job's log


# ---------------------------------------------------------------- submit


def submit(arguments: argparse.Namespace) -> int:
    cli = fleet.fleet_cli()
    if cli is None:
        _say("No fleet CLI: set FLEET_CLI or put `fleet` on PATH.")
        return 1
    if (owner := fleet.owner()) is None:
        _say("Set FLEET_OWNER to your own thread, or submit from it: the hold is yours to end.")
        return 1
    if arguments.clean_clone and arguments.from_commit:
        _say("--clean-clone runs README's Path B on one commit: no --from.")
        return 1
    if arguments.clean_clone:
        arguments.hours = 0  # nothing is held: the job ends with its readings
    if arguments.stage and not arguments.from_commit:
        _say("--stage stages a world on the old stack: name its commit with --from.")
        return 1
    tool_commit = _resolved("HEAD")
    commit = _resolved(arguments.commit)
    old = _resolved(arguments.from_commit) if arguments.from_commit else None
    name = arguments.name or f"dmw-{'try-it' if arguments.clean_clone else 'rehearse'}-{commit[:8]}"
    hold = [
        "scripts/deploy_rehearse.py", "hold",
        "--name", name,
        "--commit", commit,
        "--tool-commit", tool_commit,
        "--hold-minutes", str(round(arguments.hours * 60)),
        "--http-port", str(arguments.http_port),
        "--https-port", str(arguments.https_port),
        *(["--from", old] if old else []),
        *(["--stage", arguments.stage] if arguments.stage else []),
        *(["--clean-clone"] if arguments.clean_clone else []),
    ]  # fmt: skip
    # Its one git input (the fleet's F150): this tool's commit, carrying the commits it rehearses.
    carried = [commit, *([old] if old else [])]
    shipped = checkout_commit.carrier(REPOSITORY_ROOT, tool_commit, carried)
    source = {"git": REPOSITORY_ROOT.as_posix(), "rev": shipped}
    # README's Path B starts no Caddy.
    containers = declared(without=("caddy",) if arguments.clean_clone else ())
    reason = f"a production rehearsal of {commit[:12]} (`just deploy-rehearse`)"
    spec: dict[str, object] = {
        "id": f"{name}-{secrets.token_hex(2)}",
        "spec": fleet.DECLARED_CONTAINERS_SPEC,
        "containers": containers,
        "group": fleet.GROUP,
        # Its stack is the production one: compose.yaml's fixed network, whose `web` address the
        # server trusts, and Caddy on fixed loopback ports. A second on the same host fails
        # ("Pool overlaps": dmw-rehearse-d3cd5ce0-00cb beside dmw-rehearse-rg-move-2-c911, 30 Nov),
        # so the fleet admits one rehearsal per host, held ones too.
        **sandbox_job.ranked(arguments.decides, reason, one_per_host=True),
        "priority": PRIORITY,
        "est_min": EXPECTED_MINUTES_FROM if old or arguments.clean_clone else EXPECTED_MINUTES,
        "steps": [["sh", "-c", fleet.LINUX_STEP, "rehearse", *hold]],
        "requires": {
            "os": "linux",
            "has": ["docker-build"],
            "cores": OWN_CORES + math.ceil(sum(float(each["cpus"]) for each in containers)),
            "ram_gb": fleet.holding(OWN_RAM_GB, containers),
        },
        "inputs": [{"name": "checkout", "source": source}],
        "owner": owner,
    }
    job_id = fleet.submit(cli, spec)
    if job_id is None:
        _say("The fleet's coordinator can't be reached; nothing was submitted.")
        return 1
    proof = f", on the stored data of {old[:12]}" if old else ""
    _say(f"Submitted {job_id}: {commit[:12]}{proof}, held {arguments.hours:g} h once it is up.")
    port = arguments.https_port
    if not arguments.clean_clone:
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


def hold(arguments: argparse.Namespace) -> int:
    results = Path(os.environ["FLEET_OUT"])
    logs = results / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    summary = new_summary(arguments.commit) | {"from": arguments.from_commit}
    if arguments.clean_clone:
        return run_step(
            results / SUMMARY_FILE, summary, SETUP_MINUTES,
            lambda: _clean_clone(arguments, results, summary),
        )  # fmt: skip

    def body() -> str:
        # In the job's folder beside its checkout, which the fleet removes once the job ends.
        with tempfile.TemporaryDirectory(dir=REPOSITORY_ROOT.parent, prefix="rehearsal-") as work:
            folder = Path(work)
            installation = deploy_installation.Installation(folder / "install")
            ports = (arguments.http_port, arguments.https_port)
            stack = RehearsalStack(installation, logs, ports)
            try:
                outcome = _rehearse(stack, arguments, folder, results, summary)
            finally:
                stack.finish(summary)  # a stack left up outranks the rest
            return outcome

    return run_step(results / SUMMARY_FILE, summary, SETUP_MINUTES, body)


def _clean_clone(arguments: argparse.Namespace, results: Path, summary: dict[str, object]) -> str:
    """README's Path B on the commit (deploy_rehearsal_clone), its checkout named first as the
    rehearsal's is."""
    summary["checkout"] = checkout_commit.identity(
        REPOSITORY_ROOT, arguments.tool_commit, [arguments.commit]
    )
    _say(str(summary["checkout"]))
    return clone.body(arguments.commit, results, summary)


def _rehearse(
    stack: RehearsalStack,
    arguments: argparse.Namespace,
    folder: Path,
    results: Path,
    summary: dict[str, object],
) -> str:
    """The rehearsal's phases on its installation; its outcome. First its summary names the
    job's checkout, refused unless it holds this tool's tree and carries the commits it
    rehearses (checkout_commit.identity), which it takes by their commits."""
    rehearsed = [arguments.commit, *([arguments.from_commit] if arguments.from_commit else [])]
    summary["checkout"] = checkout_commit.identity(
        REPOSITORY_ROOT, arguments.tool_commit, rehearsed
    )
    _say(str(summary["checkout"]))
    installation = stack.installation
    new = tree(arguments.commit, folder / "new")
    old = tree(arguments.from_commit, folder / "old") if arguments.from_commit else None
    stack.setup(
        old or new, "configure", "localhost", "internal", "--name", arguments.name,
        "--http-port", str(arguments.http_port), "--https-port", str(arguments.https_port),
    )  # fmt: skip
    stored_before: dict[str, dict[int, int]] | None = None
    records_before = 0
    if old is not None:
        summary["old"] = stack.up(old)
        certificate = stack.trust_caddy(results)
        _stage(installation, arguments.stage, old, results, certificate)
        if arguments.stage is None:
            summary["old_restart"] = _offered_on_restart(stack, old, arguments, results)
            found = search.stage(installation.origin(), results / "seed")
            _checked(results, f"{arguments.from_commit[:12]} {found}")
            pinned = imports.stage(installation.origin(), results / "seed")
            _checked(results, f"{arguments.from_commit[:12]} imports {pinned}")
            rules.stage(installation.origin(), results / "seed")
        stored_before = {}
        for kind in world.STORED_KINDS:
            stored_before[kind.label] = stored = world.stored_shapes(stack.compose, kind)
            _checked(results, f"{arguments.from_commit[:12]} stored {_by_shape(stored, kind)}")
        summary["stored_before"] = stored_before
        records_before = rules.records(stack.compose)
        if stack.down("old-down", volumes=False) != 0:
            message = "the old stack didn't stop; see logs/old-down.log"
            raise SandboxError(message)
        # As a deploy of the commit checks the installation; the build inside the server image
        # is left out: its container would carry no job label.
        stack.setup(new, "check", "--host-only")
    summary["new"] = stack.up(new)
    stack.trust_caddy(results)
    if stored_before is not None:
        summary["upgrade"] = _upgraded(stack, arguments.commit, stored_before, results)
        if rules.staged(results / "seed"):
            summary["rules"] = _rules_moved(stack, new, arguments.commit, records_before, results)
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
    sample(job, peaks)
    if arguments.hold_minutes == 0:
        return "passed"
    stop_at(arguments.hold_minutes)
    held_since = time.monotonic()
    try:
        while True:
            time.sleep(SAMPLE_SECONDS)  # a signal ends the sleep with JobStopped
            sample(job, peaks)
    except JobStopped as stopped:
        summary["held_seconds"] = round(time.monotonic() - held_since)
        summary["ended_by"] = str(stopped)
    return "held"


def _stage(
    installation: deploy_installation.Installation,
    module: str | None,
    files: Path,
    results: Path,
    certificate: Path,
) -> None:
    """A world on the old stack, its people in results/seed/accounts.json: the old commit's own
    `staged-over-api:` world (seeds.StagedSeed's contract), or else deploy_rehearsal_world's."""
    seed_files = results / "seed"
    seed_files.mkdir()
    origin, token = installation.origin(), deploy_setup.setup_token(installation)
    if module is None:
        world.stage(origin, token, seed_files)
        return
    run([tool("uv"), "sync", "--directory", "server", "--locked"], files)
    staged = seeds.StagedSeed(name=f"staged-over-api:{module}", module=module, over_api=True)
    environment = {
        **own_environment(),
        "SANDBOX_ORIGIN": origin,
        "SANDBOX_SETUP_TOKEN": token,
        seeds.SEED_OUT_VARIABLE: str(seed_files),
        # The world's requests trust Caddy's authority alone; nothing else is asked of it.
        "SSL_CERT_FILE": str(certificate),
    }
    seeds.run_seed_command(staged.command, files, results / "logs", environment, None)
    if not (seed_files / seeds.ACCOUNTS_FILE).is_file():
        message = f"{module} wrote no {seeds.ACCOUNTS_FILE}; see logs/seed.log"
        raise SandboxError(message)


def _offered_on_restart(
    stack: RehearsalStack, old: Path, arguments: argparse.Namespace, results: Path
) -> object:
    """The DMW library's projects staged on OLD, and OLD's next start, which leaves its offers
    in them as its release does (deploy_rehearsal_library)."""
    seed_files = results / "seed"
    library.stage(stack.installation.origin(), seed_files)
    if stack.down("old-restart-down", volumes=False) != 0:
        message = "the old stack didn't stop for its restart; see logs/old-restart-down.log"
        raise SandboxError(message)
    restarted = stack.up(old)
    stack.trust_caddy(results)
    for line in library.offered(stack.installation.origin(), seed_files):
        _checked(results, f"{arguments.from_commit[:12]} library {line}")
    return restarted


def _upgraded(
    stack: RehearsalStack, commit: str, stored_before: dict[str, dict[int, int]], results: Path
) -> dict[str, object]:
    """The commit's stack on OLD's data: its `recover` wrote in its shape every Thread and turn
    record OLD stored in an older one and left none there, each staged Run's list line equals
    its overview, every person staged signs in, and each project staged for the DMW library
    pins its latest version with no offer waiting (deploy_rehearsal_library), and the staged
    records upload's connection moved to the import offered now (deploy_rehearsal_imports).
    First, as people would search right after the deploy: the old stack's corpus is searched,
    each search answers at once, and it finds within a bound (deploy_rehearsal_search)."""
    seed_files, origin = results / "seed", stack.installation.origin()
    searched = _staged_checks(results, commit, origin, search=(search.staged, search.answered))
    upgrades = {
        kind.label: _written(stack, commit, kind, stored_before[kind.label], results)
        for kind in world.STORED_KINDS
    }
    runs = world.read_back(origin, seed_files) if (seed_files / world.RUNS_FILE).is_file() else []
    listed = ", ".join(runs) or "none staged"
    _checked(results, f"each Run's list line equals its overview: {listed}")
    signed_in = _signed_in(stack.installation, seed_files)
    _checked(results, f"signed in: {', '.join(signed_in)}")
    after = _staged_checks(results, commit, origin, library=(library.staged, library.applied))
    after |= _staged_checks(results, commit, origin, imports=(imports.staged, imports.moved))
    return {**upgrades, **searched, "runs": runs, "signed_in": signed_in, **after}


type _Check = tuple[Callable[[Path], bool], Callable[[str, Path], list[str]]]


def _staged_checks(results: Path, commit: str, origin: str, **checks: _Check) -> dict[str, object]:
    """Each staged world's check on the commit's stack by its label, lines in check.log."""
    found: dict[str, object] = {}
    for label, (staged, check) in checks.items():
        found[label] = lines = check(origin, results / "seed") if staged(results / "seed") else []
        for line in lines:
            _checked(results, f"{commit[:12]} {label} {line}")
    return found


def _rules_moved(
    stack: RehearsalStack, new: Path, commit: str, records_before: int, results: Path
) -> list[str]:
    """The merge rules' new defaults reached every project nobody set by hand, and a second
    start of the commit's stack moves none (deploy_rehearsal_rules)."""
    seed_files, origin = results / "seed", stack.installation.origin()
    lines = rules.applied(stack.compose, origin, seed_files, records_before)
    records_after = rules.records(stack.compose)
    if stack.down("new-restart-down", volumes=False) != 0:
        message = "the commit's stack didn't stop for a second start; see logs/new-restart-down.log"
        raise SandboxError(message)
    stack.up(new)
    stack.trust_caddy(results)
    lines.append(rules.started_again(stack.compose, origin, seed_files, records_after))
    for line in lines:
        _checked(results, f"{commit[:12]} rules {line}")
    return lines


def _written(
    stack: RehearsalStack,
    commit: str,
    kind: world.StoredKind,
    stored_before: dict[int, int],
    results: Path,
) -> dict[str, object]:
    """`recover` wrote in its shape every record of `kind` OLD stored in an older one, and
    left none there."""
    recovered, name = world.recovered(stack.compose, kind), commit[:12]
    shape = recovered.shape
    written = f"{recovered.written} {kind.label} written in shape {shape}"
    _checked(results, f"{name}'s recover: {written}")
    older = sum(records for stored, records in stored_before.items() if stored < shape)
    stored_after = world.stored_shapes(stack.compose, kind)
    left = sum(records for stored, records in stored_after.items() if stored < shape)
    _checked(results, f"{name} stored {_by_shape(stored_after, kind)}, {left} in an older shape")
    if recovered.written != older or left:
        message = (
            f"recover wrote {recovered.written} of the {older} {kind.label} stored in a shape "
            f"older than {shape}, and left {left} in one"
        )
        raise SandboxError(message)
    return {"written": recovered.written, "shape": shape, "stored_after": stored_after}


def _by_shape(stored: dict[int, int], kind: world.StoredKind) -> str:
    shapes = ", ".join(f"{records} in shape {shape}" for shape, records in stored.items())
    return f"{sum(stored.values())} {kind.label} ({shapes or 'none'})"


def _checked(results: Path, line: str) -> None:
    """One line of the upgrade's check, in the job's log and in logs/check.log."""
    _say(f"CHECK {line}")
    with (results / "logs" / CHECK_LOG).open("a", encoding="utf-8") as log:
        log.write(line + "\n")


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
        staged = "with --from: OLD's own staged-over-api world (else Ada, Konrad and Runs)"
        sub.add_argument("--stage", type=_module, metavar="MODULE", help=staged)
        tried = "README's Path B on a clean clone, each command timed (deploy_rehearsal_clone)"
        sub.add_argument("--clean-clone", action="store_true", help=tried)
        if command == "submit":
            sub.add_argument("commit", nargs="?", default="HEAD")
            sub.add_argument("--hours", type=float, default=2.0, help="the hold; 0: none")
            sub.add_argument("--name", help="the rehearsal's name (default dmw-rehearse-<commit>)")
            decides = "the deploy that waits on this rehearsal: it ranks with merge gates"
            sub.add_argument("--decides", type=_decision, metavar="TEXT", help=decides)
        else:
            sub.add_argument("--commit", required=True)
            sub.add_argument("--tool-commit", required=True, help="the commit the job runs from")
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
