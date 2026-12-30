"""DMW's fleet jobs keep off the hosts DMW avoids (Johannes, 29 Nov 2026: "Don't use
gamergrill"). The fleet has no field to avoid a host, so a job an avoided host could take names
every other host `fleet check` names when it is submitted, with a `pin_reason` that quotes his
word; a job only avoided hosts can take fails before anything is submitted. The same step gives a
job that declares containers its rule for a Docker that doesn't answer (TR-339). Fictional
hosts and jobs, and a fake fleet CLI: no fleet call."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms import compact_json_text
from tests.setup.fleet_support import CHECKOUT, OWNER, bounds, completed
from tests.setup.gate_support import FICTIONAL_COMMIT, gate_unit

if TYPE_CHECKING:
    import subprocess
    from types import ModuleType

AVOIDED = importlib.import_module("gate_runner.avoided_hosts")
SETS = importlib.import_module("gate_runner.fleet_set")

WORD = 'Johannes, 29 Nov 2026: "Don\'t use host-avoided"'
FICTIONAL_AVOIDED = {"host-avoided": WORD}


def checked(job_id: str, verdicts: dict[str, str]) -> dict[str, object]:
    """`fleet check --json` for one job: each host's verdict."""
    hosts = [{"host": host, "verdict": verdict} for host, verdict in verdicts.items()]
    return {"jobs": [{"id": job_id, "hosts": hosts}]}


REQUIRES: dict[str, object] = {"os": "linux", "cores": 2, "ram_gb": 4}


def job(job_id: str = "dmw-job-1", **extra: object) -> dict[str, object]:
    return {"id": job_id, "requires": dict(REQUIRES), **extra}


class CheckingFleet:
    """The fleet CLI as `capture` runs it: `check` gives each job of the file the `verdicts`,
    `submit` takes a job; every file it was given is kept."""

    def __init__(self, verdicts: dict[str, str], check_code: int = 0) -> None:
        self.verdicts, self.check_code = verdicts, check_code
        self.files: list[tuple[str, dict[str, object]]] = []

    def __call__(self, argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        verb, payload = argv[1], json.loads(Path(argv[2]).read_text(encoding="utf-8"))
        self.files.append((verb, payload))
        if verb == "check":
            jobs = payload.get("job", [payload])
            hosts = [{"host": host, "verdict": v} for host, v in self.verdicts.items()]
            answer = {"jobs": [{"id": each["id"], "hosts": hosts} for each in jobs]}
            return completed(self.check_code, compact_json_text(answer))
        return completed(0, compact_json_text({"submitted": [payload["id"]]}))

    def submitted(self) -> list[dict[str, object]]:
        return [payload for verb, payload in self.files if verb == "submit"]


# Spec: a job an avoided host could take names every other host the fleet names, and never the
# avoided one; its pin_reason quotes the word that avoids it. A host that can't take it at submit
# stays named (gate-tool-1219, 19 Dec 2026: sandboxes pinned while phuoc-yu was closed for a while
# queued on khaleesi-wsl alone after it reopened); the fleet keeps it off one that never can.
def test_an_avoided_host_never_appears_in_the_hosts_a_job_may_take() -> None:
    answer = checked(
        "dmw-job-1",
        {"host-a": "now", "host-avoided": "now", "host-b": "later", "host-c": "never"},
    )

    (kept,) = AVOIDED.kept_off([job()], answer, FICTIONAL_AVOIDED)

    assert kept["requires"] == {**REQUIRES, "hosts": ["host-a", "host-b", "host-c"]}
    assert kept["pin_reason"] == f"DMW avoids host-avoided ({WORD})"


# Spec: the avoided host is kept off whatever it can do at submit: one that can't take the job
# now may reopen while it waits (gate-tool-1219's review). So an unpinned job is still pinned off
# it, and a job pinned to it loses it.
def test_an_avoided_host_that_cannot_take_the_job_now_is_still_kept_off() -> None:
    answer = checked("dmw-job-1", {"host-a": "later", "host-avoided": "never"})
    pinned = job()
    pinned["requires"] = {**REQUIRES, "hosts": ["host-a", "host-avoided"]}

    for spec in (job(), pinned):
        (kept,) = AVOIDED.kept_off([spec], answer, FICTIONAL_AVOIDED)
        assert kept["requires"]["hosts"] == ["host-a"]
        assert kept["pin_reason"] == f"DMW avoids host-avoided ({WORD})"


# Spec: a job pinned already (a confirming run, a sandbox --on) keeps its hosts but the avoided
# one, never widened to others, and its own reason first.
def test_a_pinned_job_keeps_its_reason_and_loses_only_the_avoided_host() -> None:
    pinned = job(pin_reason="a confirming run of dmw-job-0#1, which failed on host-c")
    pinned["requires"] = {**REQUIRES, "hosts": ["host-a", "host-avoided"]}
    answer = checked("dmw-job-1", {"host-a": "now", "host-avoided": "later", "host-c": "never"})

    (kept,) = AVOIDED.kept_off([pinned], answer, FICTIONAL_AVOIDED)

    assert kept["requires"]["hosts"] == ["host-a"]
    assert kept["pin_reason"] == (
        f"a confirming run of dmw-job-0#1, which failed on host-c; DMW avoids host-avoided ({WORD})"
    )


# Spec: when only avoided hosts can take a job, it fails closed and says so; never a silent
# fallback to the avoided host.
@pytest.mark.parametrize(
    ("answer", "refusal", "named"),
    [
        (
            checked("dmw-job-1", {"host-avoided": "now", "host-c": "never"}),
            AVOIDED.OnlyAvoidedHostsError,
            r"only host-avoided can take dmw-job-1",
        ),
        (
            checked("dmw-other", {"host-a": "now"}),
            AVOIDED.GateError,
            "named no hosts for dmw-job-1",
        ),
    ],
    ids=["only avoided hosts can take it", "the check is silent on it"],
)
def test_a_job_only_avoided_hosts_can_take_fails_closed(
    answer: dict[str, object], refusal: type[Exception], named: str
) -> None:
    with pytest.raises(refusal, match=named):
        AVOIDED.kept_off([job()], answer, FICTIONAL_AVOIDED)


# Spec: every single job DMW submits (a sandbox's, a rehearsal's) goes to the fleet without the
# avoided host; one only avoided hosts can take is never submitted.
def test_a_submitted_job_is_kept_off_the_avoided_host_and_an_all_avoided_one_is_not_submitted(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(AVOIDED, "AVOIDED_HOSTS", FICTIONAL_AVOIDED)
    fake = CheckingFleet({"host-a": "later", "host-avoided": "now"})
    monkeypatch.setattr(fleet, "capture", fake)

    assert fleet.submit("fleet", job()) == "dmw-job-1"
    assert [each["requires"] for each in fake.submitted()] == [{**REQUIRES, "hosts": ["host-a"]}]

    only_avoided = CheckingFleet({"host-avoided": "now"})
    monkeypatch.setattr(fleet, "capture", only_avoided)
    with pytest.raises(AVOIDED.OnlyAvoidedHostsError):
        fleet.submit("fleet", job())
    assert only_avoided.submitted() == []


# Spec: an unreachable coordinator during the check is told apart, as at submit: nothing is
# submitted and the caller decides (the gate runs here, a sandbox says so).
def test_an_unreachable_coordinator_during_the_check_submits_nothing(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = CheckingFleet({"host-a": "now"}, check_code=fleet.COORDINATOR_UNREACHABLE)
    monkeypatch.setattr(fleet, "capture", fake)

    assert fleet.submit("fleet", job()) is None
    assert fake.submitted() == []


def on_silent_docker(action: str) -> list[dict[str, object]]:
    """The fleet's rule (its owner, 30 Dec 2026) for a job whose Docker check got no answer."""
    return [{"when": "exit:125", "action": action, "max": 2}]


# Spec (TR-339, the fleet's owner, 30 Dec 2026): a job that declares containers is tried on another
# host once its Docker check got no answer; where only one host can take it, on that one again: the
# fleet fails a job that has no host left. An avoided host is none that can take it. A job without
# containers has no such check, so no rule.
@pytest.mark.parametrize(
    ("containers", "verdicts", "rule"),
    [
        (True, {"host-a": "now", "host-b": "later"}, on_silent_docker("other-host")),
        (True, {"host-a": "later", "host-c": "never"}, on_silent_docker("retry")),
        (True, {"host-a": "later", "host-avoided": "now"}, on_silent_docker("retry")),
        (False, {"host-a": "now", "host-b": "now"}, None),
    ],
)
def test_a_job_with_containers_outlives_a_docker_that_does_not_answer(
    fleet: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    verdicts: dict[str, str],
    rule: list[dict[str, object]] | None,
    *,
    containers: bool,
) -> None:
    monkeypatch.setattr(AVOIDED, "AVOIDED_HOSTS", FICTIONAL_AVOIDED)
    fake = CheckingFleet(verdicts)
    monkeypatch.setattr(fleet, "capture", fake)
    mongod = {"name": "mongod", "memory_gb": 1.0, "cpus": 1.0}

    fleet.submit("fleet", job(containers=[mongod]) if containers else job())

    (submitted,) = fake.submitted()
    assert submitted.get("on_failure") == rule


# Spec: the same answer: a rehearsal has its host to itself (`class` exclusive), so no other job
# there slows its Docker down, and is tried there again, the one host that can take it.
def test_a_rehearsal_has_its_host_to_itself_and_is_tried_there_again(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    rehearse = importlib.import_module("deploy_rehearse")
    fake = CheckingFleet({"host-a": "later", "host-c": "never"})
    monkeypatch.setenv("FLEET_OWNER", OWNER)
    monkeypatch.setattr(fleet, "fleet_cli", lambda: "fleet")
    monkeypatch.setattr(fleet, "capture", fake)
    monkeypatch.setattr(rehearse, "_resolved", lambda _revision: FICTIONAL_COMMIT)

    assert rehearse.main(["submit", "--hours", "0", "--decides", "a fictional deploy"]) == 0

    (submitted,) = fake.submitted()
    assert submitted["class"] == "exclusive"
    assert submitted["on_failure"] == on_silent_docker("retry")


# Spec: the same answer, for the other jobs that declare containers: a gate's database lane, a walk
# and a held stack move to another host and share theirs as before; the static lane declares none.
# No builder says the rule itself: the one step before a submission does.
def test_lanes_and_walks_move_to_another_host_and_still_share_theirs(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    sandbox_job = importlib.import_module("sandbox_runner.job")
    walks = importlib.import_module("sandbox_runner.walks")
    fake = CheckingFleet({"host-a": "now", "host-b": "later"})
    monkeypatch.setattr(owned, "capture", fake)
    sources = sandbox_job.Sources(CHECKOUT, FICTIONAL_COMMIT, FICTIONAL_COMMIT, None)
    walk = walks.Walk(name="sample-walk", seed="empty", text="{}")
    units = [gate_unit("static"), gate_unit("focused", tests=("tests/api",))]
    gate = SETS.gate_set(units, CHECKOUT, bounds(owned))
    sandboxes = [
        sandbox_job.spec([walk], sources, None),
        sandbox_job.held_spec("empty", sources, 18080, 18081, minutes=30),
    ]
    assert not any("on_failure" in built for built in [*gate["job"], *sandboxes])

    static, database = SETS.avoiding("fleet", gate)["job"]
    for spec in sandboxes:
        owned.submit("fleet", spec)

    assert "on_failure" not in static
    walked, held = fake.submitted()
    for moved in (database, walked, held):
        assert moved["on_failure"] == on_silent_docker("other-host")
        assert "class" not in moved


# Spec: the same answer: a job pinned to a host has only that one to be tried on again: a walk with
# a real agent, whose sign-in lives there, as the NRESE build on its build host.
def test_a_walk_pinned_to_its_sign_in_host_is_tried_there_again(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    sandbox_job = importlib.import_module("sandbox_runner.job")
    walks = importlib.import_module("sandbox_runner.walks")
    fake = CheckingFleet({"host-a": "later", "host-b": "never"})
    monkeypatch.setattr(fleet, "capture", fake)
    sources = sandbox_job.Sources(CHECKOUT, FICTIONAL_COMMIT, FICTIONAL_COMMIT, None)
    walk = walks.Walk(name="agent-walk", seed="empty", text="{}", connectors=("editor",))

    fleet.submit("fleet", sandbox_job.spec([walk], sources, None, on="host-a"))

    (submitted,) = fake.submitted()
    requires = submitted["requires"]
    assert isinstance(requires, dict)
    assert requires["hosts"] == ["host-a"]
    assert submitted["on_failure"] == on_silent_docker("retry")
