"""A gate asks the fleet one question per commit and plan, as one set of the fleet's own: a rerun
re-attaches to it, waiting never cancels, and the fleet bounds the queue and the run (the
orchestrator's gate-reattach brief, 7 Nov 2026, from the queue it measured at 11:25). Which older
gates a newer one supersedes: test_gate_supersede.py. Fictional jobs and repositories only."""

from __future__ import annotations

import importlib
import json
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms import compact_json_text
from tests.setup.fleet_support import (
    CHECKOUT,
    OWNER,
    FakeFleet,
    bounds,
    completed,
    ended,
    gate_ref,
    member_ids,
    pinned_fictional_gta,
)
from tests.setup.gate_support import FICTIONAL_COMMIT, gate_unit
from tests.setup.worktree_support import commit, git

if TYPE_CHECKING:
    import subprocess
    from pathlib import Path
    from types import ModuleType

SETS = importlib.import_module("gate_runner.fleet_set")


# Spec: brief (a): `just gate` twice at one commit with one plan submits once. The fleet answers
# the same set file with the same set (its request token is the payload's digest, `fleet submit`),
# so nothing in the file may be random or read from the clock.
def test_one_commit_and_one_plan_make_the_same_set_every_time(owned: ModuleType) -> None:
    fleet = owned
    units = [gate_unit("static"), gate_unit("focused", tests=("tests/api/a.py",))]

    first = SETS.set_text(SETS.gate_set(units, CHECKOUT, bounds(fleet)))
    second = SETS.set_text(SETS.gate_set(units, CHECKOUT, bounds(fleet)))

    assert first == second
    payload = json.loads(first)
    # Each member names its lane and commit, and carries its set's own suffix.
    suffix = str(payload["set"]["id"]).rsplit("-", 1)[1]
    assert member_ids(payload) == [
        f"dmw-gate-static-{FICTIONAL_COMMIT[:8]}-{suffix}",
        f"dmw-gate-focused-{FICTIONAL_COMMIT[:8]}-{suffix}",
    ]


# Spec: the fleet refuses a member whose id it knows, an ended job's included (fleet-core dag.rs):
# another plan at the same commit, even one sharing a lane, and `--again` are other sets with ids
# of their own, never a refused duplicate.
def test_another_plan_or_again_is_another_set_with_ids_of_its_own(owned: ModuleType) -> None:
    fleet = owned
    both = [gate_unit("static", stages=["static-checks"]), gate_unit("exchange")]
    one = [gate_unit("static", stages=["static-checks"])]

    sets = [
        SETS.gate_set(both, CHECKOUT, bounds(fleet)),
        SETS.gate_set(one, CHECKOUT, bounds(fleet)),
        SETS.gate_set(one, CHECKOUT, bounds(fleet, run=60)),
        SETS.gate_set(one, CHECKOUT, bounds(fleet), again="7f3a"),
    ]

    ids = [member for payload in sets for member in member_ids(payload)]
    assert len(set(ids)) == len(ids)
    assert len({payload["set"]["id"] for payload in sets}) == len(sets)


# Spec: brief (b) and (d): each lane runs exactly its commit and tracks the worktree's gate ref
# beside it, so `fleet list --mine` marks it stale once a newer gate moves that ref; the queue
# wait is the fleet's start deadline and `--deadline` bounds only the run (fleet-jobs SKILL.md).
def test_each_lane_pins_its_commit_tracks_the_gate_ref_and_carries_both_bounds(
    owned: ModuleType,
) -> None:
    fleet = owned

    payload = SETS.gate_set([gate_unit("static")], CHECKOUT, bounds(fleet, run=40, start=600))

    (job,) = payload["job"]
    checkout = {"git": "C:/wt/pkg", "rev": FICTIONAL_COMMIT, "tracks": "refs/worktree/dmw-gate"}
    assert job["inputs"][0] == {"name": "checkout", "source": checkout}
    assert (job["step_deadline_min"], job["start_deadline_min"]) == (40, 600)
    assert payload["set"]["owner"] == OWNER
    assert job["notify"] is False


# Spec: a set needs its owner (`fleet submit`); without one nothing is queued and the gate says
# what to set.
def test_a_gate_without_an_owner_is_refused_before_anything_is_queued(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("FLEET_OWNER", raising=False)
    monkeypatch.delenv("T3CODE_THREAD_ID", raising=False)
    fake = FakeFleet()
    monkeypatch.setattr(fleet, "capture", fake)

    with pytest.raises(fleet.GateError, match="FLEET_OWNER"):
        SETS.run_set("fleet", [gate_unit("static")], CHECKOUT, bounds(fleet))
    assert fake.calls == []


# Spec: brief (a): the second run waits on the same jobs, or reports their end; it submits no
# other set.
def test_a_rerun_waits_on_the_set_the_first_run_submitted(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fleet = owned
    fake = FakeFleet()
    waited: list[str] = []

    def wait(_cli: str, target: str, _deadline: float) -> dict[str, str]:
        waited.append(target)
        return ended(target)

    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(fleet, "wait", wait)
    monkeypatch.setattr(fleet, "report", lambda _job, _ended: 0)
    units = [gate_unit("static")]

    assert SETS.run_set("fleet", units, CHECKOUT, bounds(fleet)) == 0
    first = list(waited)
    waited.clear()
    assert SETS.run_set("fleet", units, CHECKOUT, bounds(fleet)) == 0

    assert waited == first
    assert first[0].startswith("set:dmw-gate-")
    assert "holds this gate already" in capsys.readouterr().out


# Spec: the gate's own word to a waiter ("`just gate` again with the same options waits on it
# again"), broken on 29 Nov: after a T3 restart killed its waiter, `just gate` again was refused
# with "set:dmw-gate-c8a2f128-ff1b68d3: a job with this id exists" (the orchestrator's gate-resume
# brief). The fleet replays only the very same file (fleet-scheduler sets_cli.rs: its request token
# digests the whole body), but the hosts `fleet check` names, which keep a set off the hosts DMW
# avoids, may change between two runs. So the same commit and options wait on the set the fleet
# holds, running or ended, and submit nothing new.
def test_a_rerun_after_a_dead_waiter_waits_on_the_held_set_whatever_the_hosts_say_now(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fleet = owned
    fake = FakeFleet()
    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(SETS.avoided_hosts, "AVOIDED_HOSTS", {"host-avoided": "fictional word"})
    fake.hosts = [{"host": "host-fictional", "verdict": "now"}]

    def dead_waiter(_cli: str, target: str, _deadline: float) -> dict[str, str]:
        message = f"`fleet wait {target}` gave no answer"
        raise fleet.FleetError(message)

    monkeypatch.setattr(fleet, "wait", dead_waiter)
    units = [gate_unit("static")]
    assert SETS.run_set("fleet", units, CHECKOUT, bounds(fleet)) == 1
    (held,) = fake.payloads

    fake.hosts = [*fake.hosts, {"host": "host-avoided", "verdict": "later"}]
    waited: list[str] = []

    def wait(_cli: str, target: str, _deadline: float) -> dict[str, str]:
        waited.append(target)
        return ended(target)

    monkeypatch.setattr(fleet, "wait", wait)
    monkeypatch.setattr(fleet, "report", lambda _job, _ended: 0)

    assert SETS.run_set("fleet", units, CHECKOUT, bounds(fleet)) == 0
    assert fake.payloads == [held]
    assert waited == [f"set:{SETS.set_id(held)}", *member_ids(held)]


# Spec: a missing reading fails closed (Lords rule.remote-calls-have-deadlines): when the fleet
# can't say whether it holds the set (another error, its coordinator unreachable, no answer in
# time), the set may be held, so the gate neither submits nor runs here (run_set's None).
@pytest.mark.parametrize("answer", ["error", "unreachable", "silent"])
def test_a_gate_the_fleet_cant_answer_about_its_set_submits_nothing(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch, answer: str
) -> None:
    fleet = owned
    fake = FakeFleet()

    def capture(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if argv[1] != "status":
            return fake(argv, **kwargs)
        if answer == "silent":
            raise SETS.subprocess.TimeoutExpired(argv, SETS.LOOKUP_SECONDS)
        code = 1 if answer == "error" else SETS.COORDINATOR_UNREACHABLE
        return completed(code, "", "response body is larger than request limit")

    monkeypatch.setattr(fleet, "capture", capture)

    with pytest.raises(fleet.FleetError, match="nothing submitted"):
        SETS.run_set("fleet", [gate_unit("static")], CHECKOUT, bounds(fleet))
    assert fake.verbs("submit") == []


# Spec: the orchestrator, 7 Nov 11:31 (dmw-gate-focused-04b488fd-e3f2 and five others cancelled at
# the waiter's deadline, then submitted again at the back of the queue): waiting never decides a
# job's fate. A waiter whose time runs out, or that is interrupted, cancels nothing and says how
# to re-attach and how to stop the set.
@pytest.mark.parametrize("ending", ["deadline", "interrupt"])
def test_a_waiter_that_stops_waiting_cancels_nothing(
    owned: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    ending: str,
) -> None:
    fleet = owned
    fake = FakeFleet()

    def wait(_cli: str, target: str, _deadline: float) -> dict[str, str]:
        if ending == "interrupt":
            raise KeyboardInterrupt
        message = f"fleet job {target} did not end before the deadline."
        raise fleet.FleetError(message)

    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(fleet, "wait", wait)

    if ending == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            SETS.run_set("fleet", [gate_unit("static")], CHECKOUT, bounds(fleet))
    else:
        assert SETS.run_set("fleet", [gate_unit("static")], CHECKOUT, bounds(fleet)) == 1

    assert fake.verbs("cancel") == []
    printed = capsys.readouterr()
    assert "`just gate` again" in printed.out + printed.err
    assert "fleet cancel set:dmw-gate-" in printed.out + printed.err


# Spec: I2 and `--again` (found in the live run of 7 Nov 2026, extra runs 2 and 3): a waiter says
# how to wait on its set again. The same options re-attach, but `--again` asks anew, so a waiter of
# such a set names `fleet wait set:ID` instead.
@pytest.mark.parametrize(
    ("again", "told"), [("", "`just gate` again"), ("7f3a", "`fleet wait set:")]
)
def test_a_waiter_says_how_to_wait_on_its_own_set_again(
    owned: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    again: str,
    told: str,
) -> None:
    fleet = owned
    monkeypatch.setattr(fleet, "capture", FakeFleet())
    monkeypatch.setattr(fleet, "wait", lambda _cli, target, _deadline: ended(target))
    monkeypatch.setattr(fleet, "report", lambda _job, _ended: 0)

    SETS.run_set("fleet", [gate_unit("static")], CHECKOUT, bounds(fleet), again=again)

    waiting = next(line for line in capsys.readouterr().out.splitlines() if "Waiting on" in line)
    assert told in waiting
    if again:
        assert "`just gate` again" not in waiting


class EndedWaiter:
    """`fleet wait` that answers at once with an ended job."""

    def __init__(self, argv: list[str], **_kwargs: object) -> None:
        self.argv, self.returncode = argv, 0

    def __enter__(self) -> EndedWaiter:
        return self

    def __exit__(self, *_exception: object) -> None:
        return None

    def kill(self) -> None:
        """Never reached: the answer comes at once."""

    def communicate(self, timeout: float) -> tuple[str, None]:
        del timeout
        return compact_json_text(ended(self.argv[2])), None


# Spec: the orchestrator, 7 Nov 11:31: a cancel names who cancelled (`by` in `fleet results`),
# and so does every other call the gate makes: each passes its owner.
def test_every_fleet_call_of_the_gate_names_its_owner(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fleet = owned
    fake = FakeFleet()
    waiters: list[EndedWaiter] = []

    def popen(argv: list[str], **kwargs: object) -> EndedWaiter:
        waiters.append(waiter := EndedWaiter(argv, **kwargs))
        return waiter

    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(fleet.subprocess, "Popen", popen)
    monkeypatch.setattr(fleet, "report", lambda _job, _ended: 0)
    jobs = fleet.JobSet("fleet")
    jobs.ids.append("dmw-sandbox-1")

    SETS.run_set("fleet", [gate_unit("static")], CHECKOUT, bounds(fleet))
    jobs.cancel_open()

    calls = [*fake.calls, *(waiter.argv for waiter in waiters)]
    assert {call[1] for call in calls} >= {"submit", "wait", "cancel"}
    assert all(call[-2:] == ["--owner", OWNER] for call in calls)


# Spec: brief (a) with I1 of the design note: HEAD merged onto origin/v2 is the same commit on
# every run, whatever the clock or the environment says, so a rerun asks the same question.
def test_head_merged_onto_integration_is_the_same_commit_on_every_run(
    shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    base = git(shared, "rev-parse", "HEAD").strip()
    commit(shared, "notes.txt", "integration fix\n")
    integration = git(shared, "rev-parse", "HEAD").strip()
    git(shared, "checkout", "-q", "-b", "builder", base)
    commit(shared, "builder.txt", "builder change\n")
    tip = git(shared, "rev-parse", "HEAD").strip()
    monkeypatch.setattr(cli, "ROOT", shared)

    made = []
    for when in ("2026-11-07T10:00:00+01:00", "2026-11-07T12:00:00+01:00"):
        monkeypatch.setenv("GIT_COMMITTER_DATE", when)
        monkeypatch.setenv("GIT_AUTHOR_DATE", when)
        made.append(cli.gated_commit(None, tip, integration))

    assert made[0] == made[1]
    assert git(shared, "show", "-s", "--format=%P", made[0]).split() == [tip, integration]


# Spec: brief (b) and (d) end to end, and F150: `just gate --deadline 40` moves this worktree's gate
# ref to the one commit its lanes check out, the carrier of the commit it gates with the GTA that
# commit pins (test_gate_gta_input.py), so the fleet's stale mark compares the ref with what each
# job runs; it declares 40 minutes as each lane's run and the start deadline as its queue wait; a
# dry run moves nothing and only asks `fleet check` (PI-5; test_fleet_avoided_hosts.py).
@pytest.mark.parametrize("dry_run", [True, False])
def test_the_gate_moves_its_ref_and_declares_its_bounds(
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    *,
    dry_run: bool,
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = cli.fleet
    monkeypatch.setenv("FLEET_OWNER", OWNER)
    gta = pinned_fictional_gta(shared, tmp_path, monkeypatch)
    tip = git(shared, "rev-parse", "HEAD").strip()
    no_stage = SimpleNamespace(
        packaged_in_full_gate=False,
        tray_in_full_gate=False,
        stages_at_tip=(),
        focused_tests=(),
        server_tests=frozenset(),
        change=SimpleNamespace(base=tip),
    )
    monkeypatch.setattr(cli, "ROOT", shared)
    monkeypatch.setattr(cli, "head", lambda **_: tip)
    monkeypatch.setattr(cli.levels, "classified", lambda *_args: no_stage)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(cli, "quick_checks", lambda _tip, _base: None)
    fake = FakeFleet()
    ref_at_submit: list[str] = []

    def capture(argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        if argv[1] == "submit":
            ref_at_submit.append(gate_ref(shared))
        return fake(argv, **kwargs)

    monkeypatch.setattr(fleet, "capture", capture)
    monkeypatch.setattr(fleet, "wait", lambda _cli, target, _deadline: ended(target))
    monkeypatch.setattr(fleet, "report", lambda _job, _ended: 0)
    argv = ["--deadline", "40", "--start-deadline", "600", *(["--dry-run"] if dry_run else [])]

    assert cli.main(argv) == 0

    if dry_run:
        out = capsys.readouterr().out
        printed = json.loads(out[out.index("\n{") + 1 :])
        # Only the `fleet check` that keeps it off the hosts DMW avoids: nothing submitted.
        assert [call[1] for call in fake.calls] == ["check"]
        assert gate_ref(shared) == ""
    else:
        (printed,) = fake.payloads
    (job,) = printed["job"]
    (checkout,) = job["inputs"]
    carried = checkout["source"]["rev"]
    assert git(shared, "rev-parse", f"{carried}^1", f"{carried}^2").split() == [tip, gta]
    if not dry_run:
        assert ref_at_submit == [carried]
    assert (job["step_deadline_min"], job["start_deadline_min"]) == (40, 600)
