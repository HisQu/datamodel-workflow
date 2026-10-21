"""NRESE's repository routes on a case: load once, then classify. A second look at NRESE with
what the draft route hides: the server's own clock for RL materialisation and for the DL
classification, and the DL classification's consistency verdict.

Loading goes through the commit gate (`PUT /data`): a graph the OWL 2 RL rules find
contradictory is rejected, which is this arm's RL verdict. A graph that loads is classified
(`GET /classification`, OWL 2 DL), which gives `consistent` in the DL sense.
"""

from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict, Field

from dmw_check_ab.nrese_draft import NOTHING, n_triples
from dmw_check_ab.results import Cost, PhaseSeconds, SideRun, Verdict

if TYPE_CHECKING:
    from dmw_check_ab.cases import Case
    from dmw_check_ab.nrese_server import NreseServer, ServerProcess

SIDE: Final = "nrese-repository"
REPOSITORY: Final = "/api/v1/repositories/nrese"
LOAD_TIMEOUT_SECONDS: Final = 900
HTTP_OK: Final = 200
HTTP_NO_CONTENT: Final = 204
_REJECTED_RULE: Final = re.compile(r"first: ([\w-]+) ")
_MICROSECONDS: Final = 1_000_000


class Classification(BaseModel):
    model_config = ConfigDict(extra="ignore")

    consistent: bool
    complete: bool
    engine: str
    micros: int
    unsatisfiable: list[str] = Field(default_factory=list)
    incomplete: list[str] = Field(default_factory=list)


class LastRun(BaseModel):
    model_config = ConfigDict(extra="ignore")

    inferred_triples: int
    elapsed_micros: int


class ReasoningDiagnostics(BaseModel):
    model_config = ConfigDict(extra="ignore")

    last_run: LastRun | None = None


def run_repository(server: NreseServer, case: Case) -> SideRun:
    build = _version(server)
    text, triples = n_triples(case.sources)
    idle = server.process()
    started = time.perf_counter()
    status, payload = server.request(
        "PUT",
        f"{REPOSITORY}/data?default",
        text.encode(),
        "application/n-triples",
        LOAD_TIMEOUT_SECONDS,
    )
    load_seconds = time.perf_counter() - started
    phases = [
        PhaseSeconds(name="load through the commit gate (PUT /data, RL)", seconds=load_seconds)
    ]
    if status not in (HTTP_OK, HTTP_NO_CONTENT):
        return _rejected(
            case, triples, status, payload.decode(errors="replace"), phases, server, idle
        )
    diagnostics = ReasoningDiagnostics.model_validate_json(
        server.request("GET", f"{REPOSITORY}/reasoning", b"", "text/plain", 60)[1]
    )
    started = time.perf_counter()
    status, payload = server.request(
        "GET", f"{REPOSITORY}/classification", b"", "text/plain", LOAD_TIMEOUT_SECONDS
    )
    classification_seconds = time.perf_counter() - started
    if status != HTTP_OK:
        message = f"Classification answered HTTP {status}: {payload[:300]!r}"
        raise RuntimeError(message)
    classification = Classification.model_validate_json(payload)
    phases.append(
        PhaseSeconds(name="DL classification (GET /classification)", seconds=classification_seconds)
    )
    process = server.process()
    run = diagnostics.last_run
    if run is not None:
        phases.append(
            PhaseSeconds(
                name="RL reasoning, server's clock", seconds=run.elapsed_micros / _MICROSECONDS
            )
        )
    phases.append(
        PhaseSeconds(
            name="DL classification, server's clock", seconds=classification.micros / _MICROSECONDS
        )
    )
    return SideRun(
        case_id=case.case_id,
        side=SIDE,
        verdict=Verdict(
            consistent=classification.consistent,
            unsatisfiable_classes=tuple(sorted(set(classification.unsatisfiable) - {NOTHING})),
            asserted_triples=triples,
            inferred_triples=None if run is None else run.inferred_triples,
            complete=classification.complete,
            notes=(
                "the RL commit gate accepted the load",
                f"DL classification by {classification.engine}",
                *classification.incomplete[:3],
            ),
        ),
        cost=Cost(
            wall_seconds=load_seconds + classification_seconds,
            cpu_seconds=process.cpu_seconds - idle.cpu_seconds,
            peak_mib=process.peak_mib,
            baseline_mib=idle.resident_mib,
        ),
        phases=tuple(phases),
        detail=f"{build}; server idle {idle.resident_mib:.1f} MiB; one cold run",
    )


def _rejected(
    case: Case,
    triples: int,
    status: int,
    payload: str,
    phases: list[PhaseSeconds],
    server: NreseServer,
    idle: ServerProcess,
) -> SideRun:
    """The commit gate refused the load: the graph is inconsistent by the RL rules, or the
    request failed for another reason (then `failure` says so)."""
    rule = _REJECTED_RULE.search(payload)
    refused = "mutation violates" in payload
    process = server.process()
    return SideRun(
        case_id=case.case_id,
        side=SIDE,
        verdict=Verdict(
            consistent=False if refused else None,
            unsatisfiable_classes=(),
            contradiction_rules=(rule.group(1),) if rule else (),
            asserted_triples=triples,
            complete=False,
            notes=("rejected by the RL commit gate; the graph was not classified",)
            if refused
            else (),
        ),
        cost=Cost(
            wall_seconds=sum(phase.seconds for phase in phases),
            cpu_seconds=process.cpu_seconds - idle.cpu_seconds,
            peak_mib=process.peak_mib,
            baseline_mib=idle.resident_mib,
        ),
        phases=tuple(phases),
        detail=f"server idle {idle.resident_mib:.1f} MiB",
        failure=None if refused else f"HTTP {status}: {payload[:300]}",
    )


def _version(server: NreseServer) -> str:
    version = server.get_json("/version")
    if not isinstance(version, dict):
        message = f"Unexpected /version: {version!r}"
        raise TypeError(message)
    return f"nrese-server {version.get('version')} ({version.get('reasoning_semantics')})"
