"""A gate asks the fleet one question per commit and plan, as one set of the fleet's own: a rerun
re-attaches to it, waiting never cancels, the fleet bounds the queue and the run, and a newer gate
of a worktree supersedes only that worktree's older gates (the orchestrator's gate-reattach brief,
7 Nov 2026, from the queue it measured at 11:25). Fictional jobs and repositories only."""

from __future__ import annotations

import importlib
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms import compact_json_text
from tests.setup.gate_support import FICTIONAL_COMMIT, gate_unit
from tests.setup.worktree_support import commit, git

if TYPE_CHECKING:
    from types import ModuleType

OWNER = "t3:fictional-builder"
SETS = importlib.import_module("gate_runner.fleet_set")
CHECKOUT = Path("C:/wt/pkg")
OLDER_COMMIT = "1" * 40
GTA = {"name": "gta", "source": {"git": "C:/mirror", "rev": "a" * 40}}


def completed(code: int, stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout, "")


@pytest.fixture
def owned(fleet: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    """The fleet module with a named owner and the pinned GTA as a fixed input; the gate ref of
    the fictional checkout is moved nowhere (test_the_gate_moves_its_ref... moves a real one),
    and its submission lock is a file of the test's own."""
    monkeypatch.setenv("FLEET_OWNER", OWNER)
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda _revision: GTA)
    monkeypatch.setattr(SETS, "move_gate_ref", lambda _checkout, _revision: None)
    monkeypatch.setattr(SETS, "submit_lock", lambda _checkout: tmp_path / "submit.lock")
    supersede = importlib.import_module("gate_runner.supersede")
    monkeypatch.setattr(supersede, "gate_ref_now", lambda _checkout: FICTIONAL_COMMIT)
    return fleet


def bounds(fleet: ModuleType, run: int = 40, start: int = 2880) -> object:
    return fleet.Deadlines(run_minutes=run, start_minutes=start)


def member_ids(payload: dict[str, object]) -> list[str]:
    jobs = payload["job"]
    assert isinstance(jobs, list)
    return [str(job["id"]) for job in jobs]


class FakeFleet:
    """The fleet CLI as `capture` runs it: a set file answered as the fleet answers it (a replay
    when it saw that file before), `list --mine` and `show` from what a test gives, every call
    recorded."""

    def __init__(self, mine: list[dict[str, object]] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.seen: set[str] = set()
        self.mine = mine or []
        self.specs: dict[str, dict[str, object]] = {}
        self.payloads: list[dict[str, object]] = []

    def __call__(self, argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(argv))
        verb = argv[1]
        if verb == "submit":
            text = Path(argv[2]).read_text(encoding="utf-8")
            payload = json.loads(text)
            self.payloads.append(payload)
            replayed = text in self.seen
            self.seen.add(text)
            answer = {
                "set": payload["set"]["id"],
                "members": member_ids(payload),
                "replayed": replayed,
                "warnings": [],
            }
            return completed(0, compact_json_text(answer))
        if verb == "list":
            return completed(0, compact_json_text(self.mine))
        if verb == "show":
            return completed(0, compact_json_text({"spec": self.specs[argv[2]]}))
        return completed(0, "")

    def verbs(self, verb: str) -> list[list[str]]:
        return [call for call in self.calls if call[1] == verb]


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


def ended(job_id: str, state: str = "done") -> dict[str, str]:
    return {"id": job_id, "state": state, "note": "", "results": ""}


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


def mine(job_id: str, *, stale: bool = True, state: str = "pending") -> dict[str, object]:
    return {"id": job_id, "state": state, "stale": ["moved on"] if stale else []}


def gate_job(rev: str, git_path: str = "C:/wt/pkg", tracks: str | None = None) -> dict[str, object]:
    source: dict[str, object] = {"git": git_path, "rev": rev}
    if tracks is not None:
        source["tracks"] = tracks
    return {"inputs": [{"name": "checkout", "source": source}]}


# Spec: brief (b): gating a newer commit from a worktree makes that worktree's older pending gates
# stale, and they are cancelled, except the commits a builder recorded as proofs (owner.toml
# [[proofs]]). Only the fleet's stale mark selects; the job's own spec says whose and which commit
# it is; nothing of another worktree, an untracked job or this gate's own set is touched.
def test_a_newer_gate_cancels_only_its_worktrees_older_stale_gates(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fleet = owned
    supersede = importlib.import_module("gate_runner.supersede")
    checkout = tmp_path / "wt" / "pkg"
    checkout.mkdir(parents=True)
    proof, proof_child = "2" * 40, "3" * 40
    (tmp_path / "wt" / "pkg.owner.toml").write_text(
        f'owner = "x"\n[[proofs]]\ncommit = "{proof}"\nreason = "a red check"\n', encoding="utf-8"
    )
    ref, here = fleet.GATE_REF, checkout.as_posix()
    jobs = {
        "older": gate_job(OLDER_COMMIT, here, ref),
        "older-backslashes": gate_job(OLDER_COMMIT, here.replace("/", "\\"), ref),
        "proof": gate_job(proof, here, ref),
        "merged-proof": gate_job(proof_child, here, ref),
        "this-gate": gate_job(FICTIONAL_COMMIT, here, ref),
        "other-worktree": gate_job(OLDER_COMMIT, "C:/wt/other", ref),
        "proof-ref": gate_job(OLDER_COMMIT, here, "refs/proofs/pkg/1111"),
        "untracked": gate_job(OLDER_COMMIT, here),
        "not-stale": gate_job(OLDER_COMMIT, here, ref),
    }
    fake = FakeFleet([mine(name, stale=name != "not-stale") for name in jobs])
    fake.specs = jobs
    monkeypatch.setattr(fleet, "capture", fake)
    parents = {proof_child: proof}
    monkeypatch.setattr(supersede, "first_parent", lambda _checkout, commit: parents.get(commit))
    monkeypatch.setattr(supersede, "gate_ref_now", lambda _checkout: FICTIONAL_COMMIT)

    cancelled = supersede.cancel_superseded("fleet", checkout, FICTIONAL_COMMIT)

    assert sorted(cancelled) == ["older", "older-backslashes"]
    assert sorted(call[2] for call in fake.verbs("cancel")) == ["older", "older-backslashes"]
    assert all(call[-2:] == ["--owner", OWNER] for call in fake.calls)


# Spec: I4, Sol r1 S2 (7 Nov 2026): the newest gate of a worktree is the one its gate ref names.
# A gate that submitted after a newer one moved the ref (its own jobs then make the newer ones look
# stale to the fleet: they "ask the same") cancels nothing; nor once the ref moves during its pass.
@pytest.mark.parametrize("moved", ["before", "during"])
def test_a_gate_the_ref_has_moved_past_cancels_nothing(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, moved: str
) -> None:
    fleet = owned
    supersede = importlib.import_module("gate_runner.supersede")
    checkout = tmp_path / "wt" / "pkg"
    checkout.mkdir(parents=True)
    newer = "4" * 40
    fake = FakeFleet([mine("newer-a"), mine("newer-b")])
    here = checkout.as_posix()
    fake.specs = {name: gate_job(newer, here, fleet.GATE_REF) for name in ("newer-a", "newer-b")}
    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(supersede, "first_parent", lambda _checkout, _commit: None)
    reads = iter([OLDER_COMMIT] if moved == "before" else [OLDER_COMMIT, newer, newer])
    monkeypatch.setattr(supersede, "gate_ref_now", lambda _checkout: next(reads, newer))

    assert supersede.cancel_superseded("fleet", checkout, OLDER_COMMIT) == []
    assert fake.verbs("cancel") == []


# Spec: Sol r2 on r1-S2 (7 Nov 2026): a gate moves its worktree's ref, submits and cancels what it
# supersedes while it alone submits in that worktree, so no other gate moves the ref between its
# reading and its cancel. Another gate waits; one that can't get its turn in time submits nothing
# and moves nothing.
def test_a_worktree_submits_one_gate_at_a_time(
    shared: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fleet = importlib.import_module("gate_runner.fleet")
    snapshot = importlib.import_module("gate_runner.snapshot")
    monkeypatch.setenv("FLEET_OWNER", OWNER)
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda _revision: GTA)
    fake = FakeFleet()
    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(SETS, "SUBMIT_LOCK_SECONDS", 0.5)
    tip = git(shared, "rev-parse", "HEAD").strip()
    plan = importlib.import_module("gate_runner.plan")
    unit = plan.GateUnit(tip, "static", plan.LANES["static"].stages)
    bounds_ = fleet.Deadlines(run_minutes=40, start_minutes=600)

    held = snapshot.try_lock(SETS.submit_lock(shared))
    assert held is not None
    with held, pytest.raises(fleet.FleetError, match="another gate of this worktree"):
        SETS.run_set("fleet", [unit], shared, bounds_)

    assert fake.calls == []
    assert gate_ref(shared) == ""


# Spec: rule.remote-calls-have-deadlines' fail-closed reading: when the owner file's proofs can't be
# read, the gate cancels nothing rather than risk a recorded proof.
def test_unreadable_proofs_cancel_nothing(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fleet = owned
    supersede = importlib.import_module("gate_runner.supersede")
    checkout = tmp_path / "wt" / "pkg"
    checkout.mkdir(parents=True)
    (tmp_path / "wt" / "pkg.owner.toml").write_text("[[proofs]]\ncommit = 1\n", encoding="utf-8")
    fake = FakeFleet([mine("older")])
    fake.specs = {"older": gate_job(OLDER_COMMIT, checkout.as_posix(), fleet.GATE_REF)}
    monkeypatch.setattr(fleet, "capture", fake)

    assert supersede.cancel_superseded("fleet", checkout, FICTIONAL_COMMIT) == []
    assert fake.verbs("cancel") == []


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


# Spec: brief (b) and (d) end to end: `just gate --deadline 40` moves this worktree's gate ref to
# the commit it gates, declares 40 minutes as each lane's run and the start deadline as its queue
# wait; a dry run moves nothing (PI-5).
@pytest.mark.parametrize("dry_run", [True, False])
def test_the_gate_moves_its_ref_and_declares_its_bounds(
    shared: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    dry_run: bool,
) -> None:
    cli = importlib.import_module("gate_runner.cli")
    fleet = cli.fleet
    monkeypatch.setenv("FLEET_OWNER", OWNER)
    monkeypatch.setattr(fleet.gta_input, "fleet_input", lambda _revision: GTA)
    tip = git(shared, "rev-parse", "HEAD").strip()
    no_stage = SimpleNamespace(
        packaged_in_full_gate=False, tray_in_full_gate=False, stages_at_tip=(), focused_tests=()
    )
    monkeypatch.setattr(cli, "ROOT", shared)
    monkeypatch.setattr(cli, "head", lambda **_: tip)
    monkeypatch.setattr(cli.levels, "classified", lambda *_args: no_stage)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(cli, "quick_checks", lambda _tip: None)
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
        assert fake.calls == []
        assert gate_ref(shared) == ""
    else:
        (printed,) = fake.payloads
        assert ref_at_submit == [tip]
    (job,) = printed["job"]
    assert (job["step_deadline_min"], job["start_deadline_min"]) == (40, 600)


def gate_ref(checkout: Path) -> str:
    """Where the checkout's gate ref points, or "" while it names nothing."""
    found = subprocess.run(  # noqa: S603 - fixed git argv on a fictional repository
        ["git", "-C", str(checkout), "rev-parse", "--verify", "--quiet", "refs/worktree/dmw-gate"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    return found.stdout.strip()
