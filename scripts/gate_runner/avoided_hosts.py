"""The fleet hosts DMW's jobs never take, kept off each job when it is submitted.

The fleet has no job field that avoids a host (`fleet check` refuses `exclude_hosts`, 19 Dec
2026). So a job that an avoided host could take names the hosts it may take instead
(`requires.hosts`, with a `pin_reason`): every host the fleet names but the avoided ones, also
those that can't take it at submit, so one closed for a while (phuoc-yu for DMW's Docker kinds,
19 Dec 2026) takes it once it reopens; the fleet keeps it off the hosts that can never take it.
A job pinned already (a confirming run, confirm.py) keeps its own hosts but the avoided ones.
Which hosts exist and can take a job is the fleet's answer when it is submitted (`fleet check
--json`), never a list kept here. A job that only avoided hosts can take fails before anything
is submitted. The gate's sets (fleet_set.py) and every single job (fleet.submit, so the sandbox
and the deploy rehearsal too) pass through here, so here each job that declares containers also
gets its rule for a Docker that doesn't answer, by the hosts that can take it (declared.py)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from .common import COORDINATOR_UNREACHABLE, GateError
from .declared import tried_again

if TYPE_CHECKING:
    import subprocess
    from collections.abc import Callable, Iterable, Mapping, Sequence

# DMW's setting: each host its jobs avoid, with the word that says so.
AVOIDED_HOSTS: Final[Mapping[str, str]] = {
    "gamergrill": 'Johannes, 29 Nov 2026: "Don\'t use gamergrill"',
}
# `fleet check`'s verdict for a host that can't take the job at all; `now` and `later` can.
NEVER: Final = "never"


class OnlyAvoidedHostsError(GateError):
    """No host but the ones DMW avoids can take a job: nothing was submitted."""


def split_avoided(hosts: Iterable[str], avoided: Mapping[str, str]) -> tuple[list[str], list[str]]:
    """`hosts`, sorted once each: those a DMW job may take, and those among them it avoids."""
    named = sorted(set(hosts))
    return [h for h in named if h not in avoided], [h for h in named if h in avoided]


def kept_off(
    specs: Sequence[Mapping[str, object]],
    answer: Mapping[str, object],
    avoided: Mapping[str, str],
) -> list[dict[str, object]]:
    """Each job of `specs` kept off the `avoided` hosts, by `fleet check --json`'s `answer` for
    them. A job whose hosts (its own, else every host the answer names) hold no avoided one stays
    as it is. Another names its hosts but the avoided ones, also an avoided host that can't take
    it at submit, since it may reopen while the job waits (gate-tool-1219's review), and a
    `pin_reason` that quotes why, after any reason it had. A job the answer is silent on, or that
    only avoided hosts can take, is refused. Each gets its rule for a silent Docker (tried_again) by
    the hosts left that can take it. A check the fleet refused changes nothing: its submit
    is refused the same way, with nothing queued."""
    if answer.get("refused"):
        return [dict(spec) for spec in specs]
    jobs = answer.get("jobs")
    verdicts = {
        str(job.get("id")): job.get("hosts") or []
        for job in (jobs if isinstance(jobs, list) else [])
        if isinstance(job, dict)
    }
    kept: list[dict[str, object]] = []
    for each_spec in specs:
        job_id = str(each_spec["id"])
        if job_id not in verdicts:
            message = f"`fleet check` named no hosts for {job_id}, so nothing keeps it off "
            message += f"{', '.join(sorted(avoided))}; nothing was submitted"
            raise GateError(message)
        fits = sorted(
            {str(each["host"]) for each in verdicts[job_id] if each.get("verdict") != NEVER}
        )
        spec = tried_again(each_spec, split_avoided(fits, avoided)[0])
        requires = spec.get("requires") or {}
        assert isinstance(requires, dict)  # noqa: S101 - every DMW job builder sets a table
        pinned = requires.get("hosts") or [each["host"] for each in verdicts[job_id]]
        hosts, held = split_avoided((str(host) for host in pinned), avoided)
        if not held:
            kept.append(spec)
            continue
        why = "; ".join(f"DMW avoids {host} ({avoided[host]})" for host in held)
        if not hosts or (fits and all(host in avoided for host in fits)):
            only = ", ".join(fits or sorted([*hosts, *held]))
            message = f"only {only} can take {job_id}: {why}; nothing was submitted"
            raise OnlyAvoidedHostsError(message)
        earlier = spec.get("pin_reason")
        kept.append(
            {
                **spec,
                "requires": {**requires, "hosts": hosts},
                "pin_reason": f"{earlier}; {why}" if earlier else why,
            }
        )
    return kept


def avoiding(
    call: Callable[[str, str, str], subprocess.CompletedProcess[str]],
    specs: Sequence[Mapping[str, object]],
    text: str,
) -> list[dict[str, object]] | None:
    """`specs` kept off the hosts DMW avoids (kept_off), by one `fleet check` of `text`, their
    job or set file as it will be submitted, through `call` (fleet.call bound to its CLI); None
    when the coordinator can't be reached."""
    with tempfile.TemporaryDirectory(prefix="dmw-avoided-hosts-") as folder:
        path = Path(folder) / "jobs.json"
        path.write_text(text, encoding="utf-8")
        checked = call("check", str(path), "--json")
    if checked.returncode == COORDINATOR_UNREACHABLE:
        return None
    try:
        answer = json.loads(checked.stdout)
    except json.JSONDecodeError:
        answer = None
    if not isinstance(answer, dict):
        detail = checked.stderr.strip() or checked.stdout.strip()[:200]
        message = f"`fleet check` gave no answer to read ({detail or checked.returncode}), so "
        message += "nothing keeps the jobs off the hosts DMW avoids; nothing was submitted"
        raise GateError(message)
    return kept_off(specs, answer, AVOIDED_HOSTS)
