# ruff: noqa: T201
"""A gate's lanes as one of the fleet's own sets (`fleet submit SET`, `fleet wait set:ID`), asked
once per question (the gate-reattach brief, 7 Nov 2026, after DMW held 37 fleet jobs).

One owner, one commit and one plan make the same set id every time: nothing digested into it is
random or read from the clock. So `just gate` again, after a waiter that was killed, finds the set
the fleet holds under that id and waits on it, keeping its lanes' place and aging, or reports their
end; nothing is submitted again. The fleet's own replay can't serve here: it answers only the very
same file (its request token digests the whole body), and the hosts `fleet check` names, which
keep a set off the hosts DMW avoids, may differ by the rerun (29 Nov 2026). Waiting never
decides a lane's fate: the fleet ends it, by its start deadline (the queue), its step deadline
(the run), a merge gate's `stop-rest`, or someone's `fleet cancel`."""

from __future__ import annotations

import contextlib
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import deployed_release

from . import avoided_hosts, fleet, gta_input, supersede
from .common import COORDINATOR_UNREACHABLE, run, tool
from .outcomes import NEAR_LIMIT_SHARE
from .phases import NEAR_LIMIT_FIELD, PHASES_FILE
from .plan import LANES, Purpose
from .snapshot import held_lock

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from .confirm import Confirmation
    from .plan import GateUnit

# How long reading one ended member's answer may take once its set has ended.
MEMBER_READ_SECONDS: Final = 300
# How long the look for a set held already may take: the CLI's own ride-out of an unreachable
# coordinator (120 s, `fleet wait`) and a margin.
LOOKUP_SECONDS: Final = 180
SUFFIX_LENGTH: Final = 8
# In a ref a set tracks, the place of the set's own suffix: a proof's ref is its set's alone.
SET_SLOT: Final = "{set}"
# One gate of a worktree submits at a time; a submission rides out an unreachable coordinator
# for a few minutes, so another waits that long and a little more.
SUBMIT_LOCK: Final = "dmw-gate-submit.lock"
SUBMIT_LOCK_SECONDS: Final = 600.0


class SetRefused(fleet.FleetError):
    """The fleet refused the set: nothing of it is queued."""


def required_owner() -> str:
    """The owner a set needs (`fleet submit`): FLEET_OWNER, else the T3 thread."""
    if (named := fleet.owner()) is None:
        message = (
            "a fleet gate needs its owner: set FLEET_OWNER (t3:<your thread>), or run it in a T3 "
            "thread (T3CODE_THREAD_ID); nothing was submitted"
        )
        raise fleet.FleetError(message)
    return named


def shipped_commit(units: Sequence[GateUnit], checkout: Path) -> str:
    """The one commit a set's jobs check out, its one git input (the fleet's F150): when a lane
    serves GTA, the carrier of the commit they gate, which brings GTA to the host with it
    (gta_input.carrier); else that commit itself."""
    revision = units[0].revision
    if any(LANES[unit.lane].ships_gta for unit in units):
        return gta_input.carrier(checkout, revision)
    return revision


def gate_set(  # noqa: PLR0913 - a set's lanes, where, its bounds, its identities, its repairs
    units: Sequence[GateUnit],
    checkout: Path,
    deadlines: fleet.Deadlines,
    *,
    again: str = "",
    tracks: str = fleet.GATE_REF,
    confirms: Mapping[str, Confirmation] | None = None,
) -> dict[str, object]:
    """The set file for `units`: one member per unit, each checking out the set's one commit
    (shipped_commit; `checked_out` reads it back) and tracking `tracks`, with the gate's
    `deadlines`. Its id and its members' share a suffix digested from the members themselves and
    `again`, so the same plan makes the same file and another plan, or `--again`, other ids (the
    fleet refuses an id it knows); SET_SLOT in `tracks` becomes that suffix. A lane in `confirms`
    is its failed job's confirming run on another host (confirm.py); the hosts the fleet names for
    it today are left out of the digest, so the same confirmation re-attaches. A merge gate's
    first failed lane stops the rest."""
    owner = required_owner()
    shipped = shipped_commit(units, checkout)
    # The upgrade tests' previous release, resolved here: a fleet host's repository has no tags.
    previous = deployed_release.environment(checkout, units[0].revision)

    confirmed = confirms or {}

    def jobs_tracking(ref: str, *, hosts: bool = True) -> list[dict[str, object]]:
        jobs = [
            fleet.job(
                unit,
                checkout,
                shipped=shipped,
                tracks=ref,
                deadlines=deadlines,
                declare=unit.label not in confirmed,
            )
            for unit in units
        ]
        for spec in jobs:
            if isinstance(environment := spec["env"], dict):  # fleet.job's own, always
                environment.update(previous)
        made: list[dict[str, object]] = []
        for unit, spec in zip(units, jobs, strict=True):
            if (found := confirmed.get(unit.label)) is None:
                made.append(spec)
            else:
                made.append(found.applied(spec) if hosts else found.failure.repaired(spec))
        return made

    jobs = jobs_tracking(tracks)
    identity = jobs_tracking(tracks, hosts=False)
    # The gate runs on bare Python, without the server's dmw.kernel.json_forms (Q-133).
    text = json.dumps([identity, again], sort_keys=True, separators=(",", ":"))  # noqa: TID251
    suffix = hashlib.sha256(text.encode("utf-8")).hexdigest()[:SUFFIX_LENGTH]
    if SET_SLOT in tracks:
        jobs = jobs_tracking(tracks.replace(SET_SLOT, suffix))
    for spec in jobs:
        spec["id"] = f"{spec['id']}-{suffix}"
        spec["notify"] = False
    merge = any(unit.purpose is Purpose.MERGE for unit in units)
    header = {
        "id": f"dmw-gate-{units[0].revision[:8]}-{suffix}",
        "owner": owner,
        "fail": "stop-rest" if merge else "continue",
        "notify": False,
    }
    return {"set": header, "job": jobs}


def avoiding(cli: str, payload: dict[str, object]) -> dict[str, object] | None:
    """The set file with its jobs kept off the hosts DMW avoids (avoided_hosts.py), as it is
    submitted and as a dry run prints it; None when the coordinator can't be reached."""
    jobs = payload["job"]
    assert isinstance(jobs, list)  # noqa: S101 - gate_set builds it
    kept = avoided_hosts.avoiding(partial(fleet.call, cli), jobs, set_text(payload))
    return None if kept is None else {**payload, "job": kept}


def dry_run(cli: str, payload: dict[str, object]) -> int:
    """Print the set file as the gate would submit it, kept off the hosts DMW avoids by a
    `fleet check` (avoiding); nothing is submitted."""
    if (kept := avoiding(cli, payload)) is None:
        message = "the fleet's coordinator can't be reached, so no `fleet check` names the hosts"
        raise fleet.FleetError(message)
    print(f"Fleet set (a dry run submits nothing):\n{set_text(kept)}")
    return 0


def checked_out(payload: dict[str, object]) -> str:
    """The one commit a set file's jobs check out (gate_set)."""
    jobs = payload["job"]
    assert isinstance(jobs, list)  # noqa: S101 - gate_set builds it
    return str(jobs[0]["inputs"][0]["source"]["rev"])


def set_text(payload: dict[str, object]) -> str:
    """The set file as the fleet CLI reads it, and as a dry run prints it."""
    return json.dumps(payload, indent=2)  # noqa: TID251 - bare Python, as job_text


@dataclass(frozen=True, slots=True)
class SubmittedSet:
    """What the fleet holds for a set file: its id, its members in the file's order, and whether
    the file asked what it held already (a rerun)."""

    id: str
    members: tuple[str, ...]
    replayed: bool

    @property
    def address(self) -> str:
        return f"{fleet.SET_PREFIX}{self.id}"


def set_id(payload: dict[str, object]) -> str:
    header = payload["set"]
    assert isinstance(header, dict)  # noqa: S101 - gate_set builds it
    return str(header["id"])


def held_set(answer: subprocess.CompletedProcess[str], named: str) -> SubmittedSet | None:
    """The set `fleet status set:ID --json` says the fleet holds under the id `named`, running or
    ended, as a rerun's answer; None when it holds none. Raises when the answer says neither."""
    address = f"{fleet.SET_PREFIX}{named}"
    if answer.returncode != 0:
        if f"no job {address}" in answer.stdout + answer.stderr:
            return None
        detail = answer.stderr.strip() or answer.stdout.strip()[:200] or answer.returncode
        message = f"the fleet can't say whether it holds {address} ({detail}); nothing submitted "
        message += "and nothing run here (`just gate --local` runs it on this PC)"
        raise fleet.FleetError(message)
    try:
        members = tuple(str(member["id"]) for member in json.loads(answer.stdout)["members"])
    except (ValueError, KeyError, TypeError) as error:
        message = f"`fleet status {address}` gave no set to read; nothing submitted"
        raise fleet.FleetError(message) from error
    return SubmittedSet(named, members, replayed=True)


def holding_its_lanes(submitted: SubmittedSet, payload: dict[str, object]) -> SubmittedSet:
    """`submitted`, once its members are `payload`'s lanes in their order."""
    jobs = payload["job"]
    assert isinstance(jobs, list)  # noqa: S101 - gate_set builds it
    if list(submitted.members) != [job["id"] for job in jobs]:
        message = f"{submitted.address} holds {list(submitted.members)}, not this gate's lanes"
        raise fleet.FleetError(message)
    return submitted


def submit_set(cli: str, payload: dict[str, object]) -> SubmittedSet | None:
    """The set the fleet holds for `payload`: the one it holds under its id already (held_set),
    else a new one, its jobs kept off the hosts DMW avoids (avoiding); None when the coordinator
    can't be reached once the fleet said it holds no such set (the CLI's exit 4 after its
    ride-out). A lookup that can't say, unreachable included, fails: the set may be held, so
    neither a submit nor a gate here may answer for it. A set only avoided hosts can take is
    refused before it is submitted."""
    named = set_id(payload)
    address = f"{fleet.SET_PREFIX}{named}"
    try:
        looked = fleet.call(cli, "status", address, "--json", timeout=LOOKUP_SECONDS)
    except subprocess.TimeoutExpired as error:
        message = f"`fleet status {address}`: no answer in {LOOKUP_SECONDS} s; nothing submitted"
        raise fleet.FleetError(message) from error
    if (held := held_set(looked, named)) is not None:
        return holding_its_lanes(held, payload)
    try:
        kept = avoiding(cli, payload)
    except avoided_hosts.OnlyAvoidedHostsError as error:
        raise SetRefused(str(error)) from error
    if kept is None:
        return None
    payload = kept
    with tempfile.TemporaryDirectory(prefix="dmw-gate-set-") as folder:
        path = Path(folder) / "set.json"
        path.write_text(set_text(payload), encoding="utf-8")
        answer = fleet.call(cli, "submit", str(path), "--json")
    if answer.returncode == COORDINATOR_UNREACHABLE:
        return None
    if answer.returncode != 0:
        detail = answer.stderr.strip() or answer.stdout.strip()
        message = f"the fleet refused the gate's set: {detail}"
        if "id exists" in detail:
            message += " (a lane of the same gate, whose set the fleet no longer holds: --again)"
        raise SetRefused(message)
    try:
        held = json.loads(answer.stdout)
        members = tuple(str(member) for member in held["members"])
        submitted = SubmittedSet(str(held["set"]), members, held.get("replayed") is True)
    except (ValueError, KeyError, TypeError) as error:
        message = (
            f"the fleet answered the gate's set with {answer.stdout.strip()!r}; `just gate` again "
            "with the same options asks the same and re-attaches"
        )
        raise fleet.FleetError(message) from error
    return holding_its_lanes(submitted, payload)


def reattach(submitted: SubmittedSet, *, asked_anew: bool) -> str:
    """How to wait on the set again, and how to stop it. A set asked anew (`--again`) is no
    rerun's answer: the same command would ask anew once more."""
    again = (
        f"`fleet wait {submitted.address}` waits on it again"
        if asked_anew
        else "`just gate` again with the same options waits on it again"
    )
    return f"{again}; `fleet cancel {submitted.address}` stops it."


def move_gate_ref(checkout: Path, shipped: str) -> None:
    """This worktree's gate ref to the commit its gate's jobs check out now: the fleet marks the
    older gates that track it stale (`fleet list --mine`), and the next gate's pass cancels them."""
    run([tool("git"), "update-ref", fleet.GATE_REF, shipped], checkout, quiet=True)


def submit_lock(checkout: Path) -> Path:
    """This worktree's own lock for submitting a gate, in its git directory, beside its other
    per-worktree state (refs/worktree, HEAD); never in the tree."""
    named = run([tool("git"), "rev-parse", "--git-path", SUBMIT_LOCK], checkout, quiet=True)
    path = Path(named.strip())
    return path if path.is_absolute() else checkout / path


@contextlib.contextmanager
def submitting(checkout: Path) -> Iterator[None]:
    """Held while this gate moves the worktree's ref, submits and cancels what it supersedes;
    another gate of the worktree waits for it, at most SUBMIT_LOCK_SECONDS."""
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(held_lock(submit_lock(checkout), SUBMIT_LOCK_SECONDS))
        except TimeoutError as error:
            message = f"another gate of this worktree is submitting ({error}); nothing submitted"
            raise fleet.FleetError(message) from error
        yield


def drop_ref(checkout: Path, ref: str) -> None:
    """A proof's ref, once nothing stages its commit any more (Johannes, 7 Nov 2026)."""
    run([tool("git"), "update-ref", "-d", ref], checkout, quiet=True)


def run_set(  # noqa: PLR0913 - a set's lanes, where, its bounds, its identities, its repairs
    cli: str,
    units: Sequence[GateUnit],
    checkout: Path,
    deadlines: fleet.Deadlines,
    *,
    again: str = "",
    tracks: str = fleet.GATE_REF,
    confirms: Mapping[str, Confirmation] | None = None,
) -> int | None:
    """The gate's lanes as one set, waited for until the fleet ends it; then each lane's log and
    one verdict naming the lanes that failed, and those the set cancelled once one had. A gate
    (tracking the gate ref) moves the ref to the commit its jobs check out before it submits, and
    once submitted cancels the older gates of this worktree it supersedes. A proof (tracking a ref
    of its own under PROOF_REFS, named by its set) makes that ref, at that commit too, before it
    submits and deletes it when the fleet refused the set or the set has ended; when the fleet
    may hold the set (no answer), the ref stays. The gate's exit status, or None when the
    coordinator can't be reached before anything was queued."""
    payload = gate_set(units, checkout, deadlines, again=again, tracks=tracks, confirms=confirms)
    shipped = checked_out(payload)
    tracked = tracks.replace(SET_SLOT, set_id(payload).rsplit("-", 1)[1])
    proof = tracked.startswith(fleet.PROOF_REFS)
    # Moving the ref, submitting and cancelling what it supersedes, one gate of a worktree at a
    # time: no other gate moves the ref between this one's reading and its cancel (Sol r2).
    with submitting(checkout):
        if tracked == fleet.GATE_REF:
            move_gate_ref(checkout, shipped)
        elif proof:
            run([tool("git"), "update-ref", tracked, shipped], checkout, quiet=True)
        try:
            submitted = submit_set(cli, payload)
        except SetRefused:
            if proof:
                drop_ref(checkout, tracked)
            raise
        if submitted is None:
            if proof:
                print(f"{tracked} stays: the fleet may hold its set; the same proof re-attaches.")
            return None
        lanes = dict(zip(submitted.members, (unit.label for unit in units), strict=True))
        for job_id, lane in lanes.items():
            print(f"Gate lane {lane}: fleet job {job_id}; `fleet why {job_id}` says what it waits.")
        if submitted.replayed:
            print(f"The fleet holds this gate already ({submitted.address}): nothing submitted.")
        if tracked == fleet.GATE_REF:
            supersede.cancel_superseded(cli, checkout, units[0].revision, shipped)
    told = reattach(submitted, asked_anew=bool(again))
    print(f"Waiting on {submitted.address}: {bounds_text(deadlines)} {told}", flush=True)
    try:
        fleet.wait(cli, submitted.address, time.monotonic() + deadlines.waiter_minutes * 60)
    except fleet.FleetError as error:
        sys.stdout.flush()
        print(
            f"\nGATE FAILED: not waited to its end, nothing cancelled ({error}). {told}",
            file=sys.stderr,
        )
        return 1
    except KeyboardInterrupt:
        print(f"\nInterrupted; nothing cancelled. {told}", file=sys.stderr, flush=True)
        raise
    if proof:
        drop_ref(checkout, tracked)
    ended = {
        job_id: fleet.wait(cli, job_id, time.monotonic() + MEMBER_READ_SECONDS) for job_id in lanes
    }
    return verdict(units[0].revision, lanes, ended)


def bounds_text(deadlines: fleet.Deadlines) -> str:
    """A gate's deadlines as `just gate --plan` and the waiter say them: the one place an agent
    reads how long to wait, so no rule or brief carries the number."""
    return (
        f"each lane may wait {deadlines.start_minutes} min to start (--start-deadline) and run "
        f"{deadlines.run_minutes} min (--deadline); the waiter gives up after "
        f"{deadlines.waiter_minutes} min and cancels nothing."
    )


def near_limits(lanes: dict[str, str], ended: dict[str, dict[str, str]]) -> list[str]:
    """Each lane's tests that passed near their limit, as its phase log records them (phases.py);
    a log that is missing or doesn't read names none."""
    found: list[str] = []
    for job_id, lane in lanes.items():
        if not (results := ended[job_id].get("results")):
            continue
        try:
            log = json.loads((Path(results) / PHASES_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        near = log.get(NEAR_LIMIT_FIELD) if isinstance(log, dict) else None
        found += [f"  {lane}: {line}" for line in near or [] if isinstance(line, str)]
    return found


def verdict(revision: str, lanes: dict[str, str], ended: dict[str, dict[str, str]]) -> int:
    """Each lane's log, the tests that passed near their limit (a warning that decides
    nothing), then one line naming the lanes that failed and those cancelled."""
    not_passed = [job_id for job_id in lanes if fleet.report(job_id, ended[job_id]) != 0]
    cancelled = [lanes[job] for job in not_passed if ended[job].get("state") == fleet.CANCELLED]
    failed = [lanes[job] for job in not_passed if lanes[job] not in cancelled]
    if near := near_limits(lanes, ended):
        print(f"\nWarning, tests near their time limit (above {NEAR_LIMIT_SHARE:.0%}):")
        print("\n".join(near))
    sys.stdout.flush()  # the verdict stays the last line, also when stderr is not stdout
    if not_passed:
        named = [f"lanes {', '.join(failed)} failed"] if failed else []
        named += [f"lanes {', '.join(cancelled)} cancelled"] if cancelled else []
        print(f"\nGATE FAILED at {revision[:9]}: {'; '.join(named)}.", file=sys.stderr)
        return 1
    print(f"\nGATE PASSED at {revision[:9]}: lanes {', '.join(lanes.values())} passed.")
    return 0
