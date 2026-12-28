# ruff: noqa: T201
"""A gate's confirming rerun of a lane that failed on one host (`just gate --confirm JOB`).

After a diagnosed failure the fleet refuses the same steps, env and inputs (its F3, job spec 12)
unless the job says what was repaired, and a run on another host than the failed one is such a
repair (fleet-jobs SKILL.md, "After a failure"; TR-47, TR-187). The gate reads the failed job's
result and host from the fleet, asks the fleet which other hosts could take the lane, and gives
that lane's job `spec`, `repair`, those `hosts` and a `pin_reason`. Every other lane's job stays
as it is, so the set runs again whole: a merge gate's first failure cancelled lanes, which must
run too.

The confirming job declares no containers. The fleet reads declared containers only at spec 9
and a repair only from spec 12, and refuses each combination ("declared containers need spec =
9, the spec of their watched steps, not 12"; "repair needs job spec 12"; `fleet check`, 19 Dec
2026), so a lane that declares its MongoDB could never be confirmed. Undeclared, it runs on the
hosts that take an undeclared Docker job, which `fleet check` names, until the fleet admits
both together (a defect for its owner, gate-tool-1219)."""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from . import fleet
from .avoided_hosts import AVOIDED_HOSTS, NEVER, split_avoided
from .common import GateError
from .declared import declared_containers

if TYPE_CHECKING:
    import argparse
    from collections.abc import Mapping, Sequence

    from .plan import GateUnit

# The fleet's job spec that reads `repair` (its F3); a job declaring a later one keeps it.
REPAIR_SPEC: Final = 12
FAILED: Final = "failed"


@dataclass(frozen=True, slots=True)
class Failure:
    """A lane's failed fleet job: its id, its result (`<job>#<run>`) and the host it failed on."""

    job: str
    result: str
    host: str

    def repaired(self, spec: Mapping[str, object]) -> dict[str, object]:
        """`spec` as the confirming run of this failure, still free to take any host."""
        declared = spec.get("spec")
        number = max(declared if isinstance(declared, int) else 0, REPAIR_SPEC)
        return {
            **spec,
            "spec": number,
            "repair": f"confirming {self.result} on another host than {self.host}",
            "pin_reason": f"a confirming run of {self.result}, which failed on {self.host}",
        }


@dataclass(frozen=True, slots=True)
class Confirmation:
    """A failure and the other hosts its lane's confirming run may take."""

    failure: Failure
    hosts: tuple[str, ...]

    def applied(self, spec: Mapping[str, object]) -> dict[str, object]:
        """The lane's job as its confirming run: the repair, and only those hosts."""
        requires = spec["requires"]
        assert isinstance(requires, dict)  # noqa: S101 - fleet.job builds it
        return {**self.failure.repaired(spec), "requires": {**requires, "hosts": list(self.hosts)}}


def add_option(parser: argparse.ArgumentParser) -> None:
    """`--confirm`, repeatable, on the gate's command line (cli.py)."""
    parser.add_argument(
        "--confirm",
        action="append",
        metavar="JOB[#RUN]",
        help="with the same commit and options as the gate whose lane JOB failed: run that lane "
        "on another host than the one it failed on, a repair the fleet admits (its spec 12), and "
        "every other lane as it is; once for each failed lane (gate_runner/confirm.py)",
    )


def refuse(named: Sequence[str] | None, why: str) -> None:
    """Refused when --confirm names a failure on a route that can't confirm it: `why`."""
    if named:
        message = f"--confirm {why}"
        raise GateError(message)


def lane_of(job: str, units: Sequence[GateUnit]) -> GateUnit:
    """The unit of this gate whose job `job` was: its lane at its commit, in any set."""
    found = [unit for unit in units if job.startswith(f"{fleet.job_stem(unit)}-")]
    if len(found) != 1:
        lanes = ", ".join(fleet.job_stem(unit) for unit in units)
        message = (
            f"--confirm {job} names no lane of this gate ({lanes}): give the same commit and "
            "options as the gate whose lane failed"
        )
        raise GateError(message)
    return found[0]


def other_hosts(
    answer: Mapping[str, object], failed_host: str, *, undeclared: bool = False
) -> tuple[str, ...]:
    """From `fleet check --json` of the repaired job: every host that can take it, now or later,
    but the one it failed on and those DMW avoids (avoided_hosts.py, the first run's rule);
    refused when the fleet would refuse the job, or no other host fits, with why: the hosts
    avoided, and for a lane that declares its containers (`undeclared` here) that the fleet
    takes none with a repair (TR-188), which leaves it the hosts without an envelope."""
    if refused := answer.get("refused"):
        message = f"the fleet would refuse the confirming run: {refused}"
        raise fleet.FleetError(message)
    jobs = answer.get("jobs")
    verdicts = jobs[0].get("hosts", []) if isinstance(jobs, list) and jobs else []
    fits = {str(each["host"]) for each in verdicts if each.get("verdict") != NEVER} - {failed_host}
    hosts, held = split_avoided(fits, AVOIDED_HOSTS)
    if hosts:
        return tuple(hosts)
    message = f"no host but {failed_host} can take this lane's confirming run"
    for host in held:
        message += f", which DMW avoids on {host} ({AVOIDED_HOSTS[host]})"
    if undeclared:
        message += (
            "; it declares no containers, since the fleet takes none with a repair (spec 12, "
            "TR-188), so only a host without an envelope may take it"
        )
    message += "; nothing was submitted"
    raise GateError(message)


def read(cli: str, *arguments: str) -> dict[str, object]:
    """One fleet CLI call's JSON answer, which must be an object."""
    answer = fleet.call(cli, *arguments, "--json")
    try:
        found = json.loads(answer.stdout)
    except json.JSONDecodeError:
        found = None
    if not isinstance(found, dict):
        detail = answer.stderr.strip() or answer.stdout.strip()[:200] or f"exit {answer.returncode}"
        message = f"`fleet {' '.join(arguments)}` gave no answer to read: {detail}"
        raise fleet.FleetError(message)
    return found


def failure(cli: str, named: str) -> Failure:
    """The failure `named` (`JOB` or `JOB#RUN`) as the fleet holds it: failed, with its host
    (`fleet status`) and its last result (`fleet results`), which a given RUN must be."""
    job, _, run = named.partition("#")
    status = read(cli, "status", job)
    if status.get("state") != FAILED:
        message = f"--confirm {named}: the fleet holds {job} {status.get('state')}, not failed"
        raise GateError(message)
    host = status.get("host")
    result = read(cli, "results", job).get("result")
    result_id = result.get("id") if isinstance(result, dict) else None
    if not isinstance(host, str) or not host or not isinstance(result_id, str):
        message = f"--confirm {named}: the fleet names no host or result for {job}"
        raise fleet.FleetError(message)
    if run and result_id != named:
        message = f"--confirm {named}: the fleet's last result of {job} is {result_id}"
        raise GateError(message)
    return Failure(job, result_id, host)


def checked(cli: str, spec: Mapping[str, object]) -> dict[str, object]:
    """`fleet check --json` of one job: a dry run, nothing queued."""
    with tempfile.TemporaryDirectory(prefix="dmw-gate-confirm-") as folder:
        path = Path(folder) / "job.json"
        path.write_text(fleet.job_text(dict(spec)), encoding="utf-8")
        return read(cli, "check", str(path))


def confirmations(
    cli: str,
    units: Sequence[GateUnit],
    named: Sequence[str],
    checkout: Path,
    deadlines: fleet.Deadlines,
) -> dict[str, Confirmation]:
    """Each named failure's confirmation, by its lane's label; a lane named twice is refused."""
    found: dict[str, Confirmation] = {}
    for each in named:
        failed = failure(cli, each)
        unit = lane_of(failed.job, units)
        if unit.label in found:
            message = f"--confirm names lane {unit.label} twice"
            raise GateError(message)
        probe = failed.repaired(fleet.job(unit, checkout, deadlines=deadlines, declare=False))
        undeclared = declared_containers(unit) is not None
        hosts = other_hosts(checked(cli, probe), failed.host, undeclared=undeclared)
        found[unit.label] = Confirmation(failed, hosts)
        print(f"Lane {unit.label} confirms {failed.result} (failed on {failed.host}) on {hosts}.")
    return found
