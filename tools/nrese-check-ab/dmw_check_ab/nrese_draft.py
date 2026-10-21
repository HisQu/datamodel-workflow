"""NRESE's draft-check route (`POST /api/v1/draft-check`, protocol `dmw-store-check/1`) on a
case: the reasoning operation, and an `ASK {}` query on the same data as a load-only probe.

Every call builds a throwaway store, so the probe's time is what building and loading costs
and the reasoning call's time minus it is what reasoning and classification cost (both
include HTTP and JSON). The route has no switch between OWL 2 RL and OWL 2 DL: one reply
carries the RL verdict (`logical_consistent`, the inferred count) and the DL classification's
unsatisfiable classes, so the harness reads one reply two ways.
"""

from __future__ import annotations

import hashlib
import json
import re
import statistics
import time
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict, Field
from rdflib import Graph

from dmw_check_ab.results import Cost, PhaseSeconds, SideRun, Verdict

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.checks import RdfGraphSource

    from dmw_check_ab.cases import Case
    from dmw_check_ab.nrese_server import NreseServer

PROTOCOL: Final = "dmw-store-check/1"
SEMANTICS: Final = "nrese:draft-check/1"
PROFILE: Final = "owl2-rl"
SIDE: Final = "nrese-draft"
MAXIMUM_SECONDS: Final = 600.0
NOTHING: Final = "http://www.w3.org/2002/07/owl#Nothing"
_DETAIL: Final = re.compile(r"(\d+) consistency violations, (\d+) inferred statements")
_LISTED_NOTES: Final = 4


class DraftReply(BaseModel):
    model_config = ConfigDict(extra="ignore")

    terminal_status: str
    complete: bool
    unsupported: list[str]
    detail: str
    logical_consistent: bool | None
    unsatisfiable_classes: list[str] = Field(default_factory=list)


def n_triples(sources: Sequence[RdfGraphSource]) -> tuple[str, int]:
    """The sources merged into one graph, as N-Triples with the triple count: the graph
    DMW's engine builds (rdflib parses both)."""
    graph = Graph(bind_namespaces="none")
    for source in sources:
        graph.parse(data=source.turtle, format="turtle")
    return graph.serialize(format="nt", encoding="utf-8").decode(), len(graph)


def draft_request(
    server_build: str,
    operation: str,
    *,
    data: str,
    schema: str | None = None,
    query: str | None = None,
    scope: str,
) -> bytes:
    inputs = {"data": data, "schema": schema, "query": query}
    hashes = {
        key: hashlib.sha256(value.encode()).hexdigest()
        for key, value in (
            ("@active_data", data),
            ("@active_schema", schema),
            ("@query", query),
        )
        if value is not None
    }
    request = {
        "protocol": PROTOCOL,
        "operation": operation,
        "request_sha256": hashlib.sha256(json.dumps([operation, hashes]).encode()).hexdigest(),
        "scope": {"harness": "dmw-nrese-check-ab", "case": scope},
        "build_id": server_build,
        "semantics_id": SEMANTICS,
        "profile": PROFILE,
        "input_hashes": hashes,
        "limits": {
            "max_seconds": MAXIMUM_SECONDS,
            "max_results": 100_000,
            "max_triples": 20_000_000,
        },
        "inputs": {key: value for key, value in inputs.items() if value is not None},
    }
    return json.dumps(request).encode()


def _post(server: NreseServer, body: bytes) -> tuple[DraftReply, float]:
    started = time.perf_counter()
    status, payload = server.request(
        "POST", "/api/v1/draft-check", body, "application/json", MAXIMUM_SECONDS + 60
    )
    seconds = time.perf_counter() - started
    if status != 200:
        message = f"The draft check answered HTTP {status}: {payload[:300]!r}"
        raise RuntimeError(message)
    return DraftReply.model_validate_json(payload), seconds


def server_build(server: NreseServer) -> str:
    capabilities = server.get_json("/api/v1/draft-check/capabilities")
    build = capabilities.get("build_id") if isinstance(capabilities, dict) else None
    if not isinstance(build, str):
        message = f"Unexpected capabilities: {capabilities!r}"
        raise TypeError(message)
    return build


def inferred_baseline(server: NreseServer) -> int:
    """The inferred statements NRESE reports for an empty graph: its axiomatic triples,
    which DMW's closure drops as bookkeeping. Subtracted to compare closure sizes."""
    build = server_build(server)
    reply, _ = _post(server, draft_request(build, "reasoning", data="", scope="empty"))
    return _inferred_count(reply) or 0


def _inferred_count(reply: DraftReply) -> int | None:
    found = _DETAIL.search(reply.detail)
    return int(found.group(2)) if found else None


def run_draft(server: NreseServer, case: Case, repeats: int) -> SideRun:
    build = server_build(server)
    started = time.perf_counter()
    everything, triples = n_triples(case.sources)
    conversion = time.perf_counter() - started
    model, _ = n_triples(case.model)
    data = n_triples(case.data)[0] if case.data else None
    idle = server.process()
    probe = draft_request(build, "query", data=everything, query="ASK {}", scope=case.case_id)
    reasoning = draft_request(
        build, "reasoning", data=data if data is not None else "", schema=model, scope=case.case_id
    )
    probe_walls = [_post(server, probe)[1] for _ in range(repeats)]
    before = server.process()
    replies = [_post(server, reasoning) for _ in range(repeats)]
    after = server.process()
    first = replies[0][0]
    walls = [seconds for _, seconds in replies]
    median_wall = statistics.median(walls)
    median_probe = statistics.median(probe_walls)
    failure = (
        None
        if first.terminal_status == "completed"
        else f"{first.terminal_status}: {first.detail} {first.unsupported[:_LISTED_NOTES]}"
    )
    return SideRun(
        case_id=case.case_id,
        side=SIDE,
        verdict=Verdict(
            consistent=first.logical_consistent,
            unsatisfiable_classes=tuple(sorted(set(first.unsatisfiable_classes) - {NOTHING})),
            asserted_triples=triples,
            inferred_triples=_inferred_count(first),
            complete=first.complete,
            notes=tuple(first.unsupported[:_LISTED_NOTES]),
        ),
        cost=Cost(
            wall_seconds=median_wall,
            cpu_seconds=(after.cpu_seconds - before.cpu_seconds) / repeats,
            peak_mib=after.peak_mib,
            baseline_mib=idle.resident_mib,
        ),
        phases=(
            PhaseSeconds(name="client: Turtle to N-Triples (rdflib)", seconds=conversion),
            PhaseSeconds(
                name="build store and load N-Triples (ASK probe call)", seconds=median_probe
            ),
            PhaseSeconds(
                name="RL materialisation and DL classification (reasoning call minus probe)",
                seconds=max(median_wall - median_probe, 0.0),
            ),
        ),
        detail=(
            f"{build}; server idle {idle.resident_mib:.1f} MiB; "
            f"reasoning calls {', '.join(f'{wall:.3f}' for wall in walls)} s (first is cold); "
            f"probe calls {', '.join(f'{wall:.3f}' for wall in probe_walls)} s; "
            f"reply: {first.detail}"
        ),
        failure=failure,
    )
