"""DMW's fleet jobs keep off the hosts DMW avoids (Johannes, 29 Nov 2026: "Don't use
gamergrill"). The fleet has no field to avoid a host, so a job an avoided host could take names
the other hosts that can, read from `fleet check` when it is submitted, with a `pin_reason` that
quotes his word; a job only avoided hosts can take fails before anything is submitted. Fictional
hosts and jobs, and a fake fleet CLI: no fleet call."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms import compact_json_text
from tests.setup.fleet_support import CHECKOUT, bounds, completed
from tests.setup.gate_support import gate_unit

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


# Spec: his word is DMW's setting: gamergrill is avoided, the reason quoting him and its date.
def test_dmw_avoids_gamergrill_on_his_word() -> None:
    assert AVOIDED.AVOIDED_HOSTS == {"gamergrill": 'Johannes, 29 Nov 2026: "Don\'t use gamergrill"'}


# Spec: a job an avoided host could take names every other host that can take it, now or later,
# and never the avoided one; its pin_reason quotes the word that avoids it.
def test_an_avoided_host_never_appears_in_the_hosts_a_job_may_take() -> None:
    answer = checked(
        "dmw-job-1",
        {"host-a": "now", "host-avoided": "now", "host-b": "later", "host-c": "never"},
    )

    (kept,) = AVOIDED.kept_off([job()], answer, FICTIONAL_AVOIDED)

    assert kept["requires"] == {**REQUIRES, "hosts": ["host-a", "host-b"]}
    assert kept["pin_reason"] == f"DMW avoids host-avoided ({WORD})"


# Spec: a job pinned already (a confirming run, a sandbox --on) keeps its hosts but the avoided
# one, and its own reason first.
def test_a_pinned_job_keeps_its_reason_and_loses_only_the_avoided_host() -> None:
    pinned = job(pin_reason="a confirming run of dmw-job-0#1, which failed on host-c")
    answer = checked("dmw-job-1", {"host-a": "now", "host-avoided": "later", "host-c": "never"})

    (kept,) = AVOIDED.kept_off([pinned], answer, FICTIONAL_AVOIDED)

    assert kept["requires"]["hosts"] == ["host-a"]
    assert kept["pin_reason"] == (
        f"a confirming run of dmw-job-0#1, which failed on host-c; DMW avoids host-avoided ({WORD})"
    )


# Spec: a job no avoided host can take is left to the fleet's own choice, unpinned.
def test_a_job_no_avoided_host_can_take_stays_unpinned() -> None:
    answer = checked("dmw-job-1", {"host-a": "now", "host-avoided": "never"})

    assert AVOIDED.kept_off([job()], answer, FICTIONAL_AVOIDED) == [job()]


# Spec: when only avoided hosts can take a job, it fails closed and says so; never a silent
# fallback to the avoided host.
def test_a_job_only_avoided_hosts_can_take_fails_closed() -> None:
    answer = checked("dmw-job-1", {"host-avoided": "now", "host-c": "never"})

    with pytest.raises(
        AVOIDED.OnlyAvoidedHostsError, match=r"only host-avoided can take dmw-job-1"
    ):
        AVOIDED.kept_off([job()], answer, FICTIONAL_AVOIDED)


# Spec: a check that names no hosts for a job is no reading: it fails closed too.
def test_a_check_silent_on_a_job_fails_closed() -> None:
    with pytest.raises(AVOIDED.GateError, match="named no hosts for dmw-job-1"):
        AVOIDED.kept_off([job()], checked("dmw-other", {"host-a": "now"}), FICTIONAL_AVOIDED)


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


# Spec: the gate's set, as submitted and as its dry run prints it, keeps every lane off the
# avoided host; the check reads the set file the gate submits.
def test_a_gate_sets_lanes_are_kept_off_the_avoided_host(
    owned: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(AVOIDED, "AVOIDED_HOSTS", FICTIONAL_AVOIDED)
    fake = CheckingFleet({"host-a": "now", "host-avoided": "now"})
    monkeypatch.setattr(owned, "capture", fake)
    units = [gate_unit("static", stages=["static-checks"]), gate_unit("exchange")]
    payload = SETS.gate_set(units, CHECKOUT, bounds(owned))

    kept = SETS.avoiding("fleet", payload)

    assert [verb for verb, _ in fake.files] == ["check"]
    assert fake.files[0][1] == payload
    assert [lane["requires"]["hosts"] for lane in kept["job"]] == [["host-a"], ["host-a"]]
    assert all(WORD in lane["pin_reason"] for lane in kept["job"])


# Spec: an unreachable coordinator during the check is told apart, as at submit: nothing is
# submitted and the caller decides (the gate runs here, a sandbox says so).
def test_an_unreachable_coordinator_during_the_check_submits_nothing(
    fleet: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = CheckingFleet({"host-a": "now"}, check_code=fleet.COORDINATOR_UNREACHABLE)
    monkeypatch.setattr(fleet, "capture", fake)

    assert fleet.submit("fleet", job()) is None
    assert fake.submitted() == []
