"""Seed SHACL-SPARQL parity and a transaction prepare/rollback probe."""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import asdict
from typing import TYPE_CHECKING
from urllib.parse import urlencode, urlsplit

from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.kernel.checks import (
    CheckRequest,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
)
from dmw.kernel.config import ShaclEngineName
from rdflib import Graph
from rdflib.namespace import SH

from dmw_check_ab.cases import LIBRARY_ITEMS, LIBRARY_PROCESS_GRAPH, build_case
from dmw_check_ab.dmw_runner import LIMITS
from dmw_check_ab.graphdb_server import GraphdbServer, require_success
from dmw_check_ab.nrese_draft import n_triples

if TYPE_CHECKING:
    from pathlib import Path


async def dmw_shapes(shapes: bytes, data: bytes) -> dict[str, object]:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ShaclEngineName.PYSHACL_OXIGRAPH,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        started = time.perf_counter()
        report = await engine.run_checks(
            CheckRequest(
                model=(),
                data=(RdfGraphSource(name="matching data", turtle=data),),
                shapes_checks=(
                    ShapesCheck(
                        "h33-shacl",
                        RdfGraphSource(name="seed shapes", turtle=shapes),
                        InferenceMode.NONE,
                    ),
                ),
                competency_question_checks=(),
                run_consistency_checks=False,
            )
        )
        return {"wall_seconds": time.perf_counter() - started, "report": asdict(report)}
    finally:
        await engine.stop()


def transaction_probe(
    server: GraphdbServer,
    repo: str,
    data: bytes,
    out: Path,
    label: str,
    *,
    content_type: str = "application/n-triples",
) -> dict[str, object]:
    before = server.count(repo)
    status, payload, location = server.request("POST", f"/repositories/{repo}/transactions")
    require_success(status, payload)
    if location is None:
        message = "Transaction creation supplied no Location"
        raise RuntimeError(message)
    path = urlsplit(location).path
    result: dict[str, object] = {"before": before}
    started = time.perf_counter()
    try:
        status, payload, _ = server.request("PUT", path + "?action=ADD", data, content_type)
        result["add_status"] = status
        if 200 <= status < 300:
            status, payload, _ = server.request(
                "PUT", path + "?action=PREPARE", accept="text/turtle"
            )
            result["prepare_status"] = status
        result["wall_seconds"] = time.perf_counter() - started
        (out / f"{label}-prepare.txt").write_bytes(payload)
        result["report"] = report_findings(payload)
    finally:
        status, payload, _ = server.request("DELETE", path)
        result["rollback_status"] = status
    result["after"] = server.count(repo)
    result["nothing_committed"] = result["after"] == before
    return result


def report_findings(payload: bytes) -> list[dict[str, str]]:
    """Read RDF reports, including RDF4J's JSON error wrapper; retain raw evidence too."""
    text = payload.decode(errors="replace")
    try:
        wrapped = json.loads(text)
    except ValueError:
        wrapped = None
    if isinstance(wrapped, dict):
        text = str(wrapped.get("validationReport", wrapped.get("message", text)))
    start = text.find("@prefix")
    if start >= 0:
        text = text[start:]
    graph = Graph()
    try:
        graph.parse(data=text, format="turtle")
    except Exception:  # noqa: BLE001 - the raw response remains the evidence
        return []
    return sorted(
        [
            {
                "focus": str(graph.value(node, SH.focusNode) or ""),
                "message": str(graph.value(node, SH.resultMessage) or ""),
                "severity": str(graph.value(node, SH.resultSeverity) or ""),
                "component": str(graph.value(node, SH.sourceConstraintComponent) or ""),
                "shape": str(graph.value(node, SH.sourceShape) or ""),
            }
            for node in graph.subjects(SH.focusNode, None)
        ],
        key=lambda item: (item["focus"], item["message"]),
    )


def run_shacl(server: GraphdbServer, out: Path) -> dict[str, object]:
    shapes = (LIBRARY_ITEMS / "shapes" / "dmw-process-shapes.ttl").read_bytes()
    case = build_case(LIBRARY_PROCESS_GRAPH)
    data, _ = n_triples(case.sources)
    result: dict[str, object] = {"dmw": asyncio.run(dmw_shapes(shapes, data.encode()))}
    repo = "h33-shacl"
    server.create(repo, shacl=True)
    try:
        context = urlencode({"context": "<http://rdf4j.org/schema/rdf4j#SHACLShapeGraph>"})
        status, payload, _ = server.request(
            "POST", f"/repositories/{repo}/statements?{context}", shapes, "text/turtle"
        )
        (out / "seed-shapes-load.txt").write_bytes(payload)
        result["shapes_load_status"] = status
        if 200 <= status < 300:
            result["seed_transaction"] = transaction_probe(server, repo, data.encode(), out, "seed")
    finally:
        server.delete(repo)
    # A tiny SPARQL control distinguishes unsupported seed features from transaction support.
    control = b"""@prefix sh: <http://www.w3.org/ns/shacl#> .
<urn:h33:shape> a sh:NodeShape ; sh:targetClass <urn:h33:Class> ; sh:sparql [
 a sh:SPARQLConstraint ; sh:message "bad value {?value}" ;
 sh:select "SELECT $this ?value WHERE { $this <urn:h33:p> ?value }" ] ."""
    server.create(repo, shacl=True)
    try:
        status, payload, _ = server.request(
            "POST", f"/repositories/{repo}/statements?{context}", control, "text/turtle"
        )
        require_success(status, payload)
        invalid = b"<urn:h33:x> a <urn:h33:Class> ; <urn:h33:p> 7 ."
        result["control_dmw"] = asyncio.run(dmw_shapes(control, invalid))
        invalid_nt = Graph().parse(data=invalid, format="turtle").serialize(format="nt").encode()
        result["invalid_control"] = transaction_probe(server, repo, invalid_nt, out, "control")
        valid = b"<urn:h33:valid> <urn:h33:p> <urn:h33:value> .\n"
        result["valid_control"] = transaction_probe(server, repo, valid, out, "valid")
        context_data = b"""<urn:h33:context> {
            <urn:h33:context-only> a <urn:h33:Class> ; <urn:h33:p> 7 . }"""
        result["context_only_target"] = transaction_probe(
            server, repo, context_data, out, "context", content_type="application/trig"
        )
    finally:
        server.delete(repo)
    return result
