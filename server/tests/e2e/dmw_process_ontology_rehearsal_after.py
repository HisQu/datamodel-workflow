"""Post-walk evidence collector for the DMW process ontology real-LLM rehearsal.

    python -m tests.e2e.dmw_process_ontology_rehearsal_after --sandbox-after

Reads the completed Run, its agent turn timing/usage/tool calls, the proposed & merged
change set's checks report, every RDF provenance & process graph served by the app, runs
the statement-audit queries (A2, A3, A4, A6, A7, FA, FB, FC) on those graphs, and runs
`patched_source` against the shipped `dmw-process.ttl`. Writes `rehearsal-summary.json`,
`patched-dmw-process.diff` and `audit/` into `SANDBOX_AFTER_OUT`. Fictional data only.
"""

from __future__ import annotations

import difflib
import sys
from datetime import datetime
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.term_alignment.upstream_patches import patched_source
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.released_ontologies import released_ontology
from tests.e2e.sandbox_seed import after_walk
from tests.e2e.statement_audit import QUERIES, Evidence, _rows, collect
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from tests.e2e.sandbox_seed import ApiSession

SYNTAX: Final = OxigraphRdfSyntax()
MAXIMUM_TRIPLES: Final = 100_000
MODULE_ID: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
PROCESS_PATH: Final = "server/src/dmw/content/process/graph/dmw-process.ttl"
AUDIT_QUERIES: Final = (
    "a2-step-run",
    "a3-definition",
    "a4-pins",
    "a6-llm",
    "a7-reviews",
    "fa-pin-mismatch",
    "fb-approvals",
    "fc-superseded",
)

# A7 adapted for a change-set output (whose review is a Merge rather than an Acceptance):
# checks whether every pin/definition/workflow of the generating step run was covered before Run.
A7_WITHOUT_ACCEPTANCE: Final = """\
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX pplan: <http://purl.org/net/p-plan#>
PREFIX dmwp: <https://w3id.org/hisqu/dmw/process#>
PREFIX dmwt: <https://w3id.org/hisqu/dmw/terms#>
PREFIX dcterms: <http://purl.org/dc/terms/>
SELECT DISTINCT ?result ?version ?changeSet ?mergedBy ?coverage ?coveredBy ?coveredBeforeRun
WHERE {
  {
    SELECT DISTINCT ?result ?version ?runStart WHERE {
      VALUES ?result { <urn:dmw-audit:result> }
      ?result (prov:wasDerivedFrom|prov:wasRevisionOf)* ?origin .
      ?origin prov:wasGeneratedBy/dcterms:isPartOf? ?stepRun .
      FILTER NOT EXISTS { ?origin prov:wasRevisionOf ?earlier }
      ?stepRun pplan:correspondsToStep ?anyStep ; dcterms:isPartOf ?run .
      ?run dcterms:type dmwt:Run ; prov:startedAtTime ?runStart .
      {
        ?stepRun dmwp:ranDefinition ?version
      } UNION {
        ?stepRun dmwp:ranDefinition/(
          dmwp:usesPrompt|dmwp:usesAgentInstructions|dmwp:usesSkill|dmwp:usesTool|
          dmwp:offersTalk|dmwp:proposesSuccessorOf|dmwp:usesDefaultValue
        ) ?version
      } UNION {
        ?stepRun dmwp:ranDefinition/dmwp:binds/dmwp:bindsVersion ?version
      } UNION {
        ?stepRun pplan:correspondsToStep/dmwp:hasDefinitionBinding/dmwp:bindsDefinition ?version
      } UNION {
        ?stepRun pplan:correspondsToStep/pplan:isStepOfPlan ?version
      } UNION {
        ?stepRun prov:used ?input . ?input prov:wasDerivedFrom|prov:wasRevisionOf ?version .
        FILTER NOT EXISTS { ?input dmwp:versionOf ?anyItem }
      }
    }
  }
  {
    SELECT DISTINCT ?merge ?changeSet ?base ?merged ?mergedBy ?module WHERE {
      ?merge dcterms:type dmwt:Merge ; prov:used ?changeSet , ?base ; prov:generated ?merged ;
             prov:qualifiedAssociation ?association .
      ?association prov:agent ?mergedBy ; prov:hadRole dmwt:CuratorRole .
      ?changeSet a dmwp:ChangeSet ; dcterms:isPartOf ?module .
      ?base a dmwp:ContentVersion .
      FILTER NOT EXISTS { ?merge prov:used ?report . ?report prov:wasGeneratedBy/prov:used ?base }
    }
  }
  GRAPH ?merged {
    ?version dmwp:versionOf ?item ; dmwp:contentDigest|dmwp:fileDigest ?digest .
    ?item dmwp:inModule|dmwp:isPartOf ?module
  }
  FILTER NOT EXISTS { GRAPH ?base { ?version dmwp:contentDigest|dmwp:fileDigest ?anyDigest } }
  OPTIONAL {
    {
      ?merge dmwp:coversVersion ?version .
      BIND (?merge AS ?decision)
      BIND ("merge" AS ?decisionKind)
    } UNION {
      ?merge prov:wasInformedBy ?decision .
      ?decision dcterms:type dmwt:Approval ; dmwp:coversVersion ?version .
      BIND ("approval" AS ?decisionKind)
    }
    ?decision prov:endedAtTime ?decidedAt ; prov:qualifiedAssociation ?decider .
    ?decider prov:agent ?coveredBy ; prov:hadRole dmwt:CuratorRole .
  }
  BIND (COALESCE(?decisionKind, "none recorded") AS ?coverage)
  BIND (?decidedAt < ?runStart AS ?coveredBeforeRun)
}
"""


def _get(session: ApiSession, path: str) -> JsonValue:
    response = session.client.get(path, headers=session.headers)
    assert response.status_code == 200, (path, response.status_code, response.text[:300])
    body: JsonValue = response.json()
    return body


def _graph(text: str) -> CanonicalGraph:
    parsed = SYNTAX.parse_turtle(
        text.replace("\r\n", "\n").encode("utf-8"), maximum_triples=MAXIMUM_TRIPLES
    )
    return canonical_graph(parsed.triples, SYNTAX)


def _json_rows(rows: list[dict[str, str]]) -> list[JsonValue]:
    out: list[JsonValue] = []
    for row in rows:
        item: dict[str, JsonValue] = {}
        item.update(row)
        out.append(item)
    return out


def _agent_turn_summary(entries: list[object]) -> dict[str, JsonValue]:
    propose_turn_id: str | None = None
    requested_at: str | None = None
    finished_at: str | None = None
    started_at: str | None = None
    turn_finished_at: str | None = None
    versions_used: JsonValue = None
    usage: JsonValue = None
    agent: JsonValue = None
    outcome: str | None = None
    output_entry: int | None = None
    change_set_id: str | None = None
    agent_messages: list[JsonValue] = []
    tool_calls: list[JsonValue] = []
    for entry in entries:
        payload = at(entry, "payload")
        if not isinstance(payload, dict):
            continue
        kind = payload.get("kind")
        if kind == "turn_requested" and payload.get("step_key") == "propose":
            propose_turn_id = str(payload.get("turn_id"))
            requested_at = str(at(entry, "at"))
            versions_used = payload.get("versions_used")
        elif kind == "turn_finished" and payload.get("turn_id") == propose_turn_id:
            finished_at = str(at(entry, "at"))
            started_at = str(payload["started_at"]) if payload.get("started_at") else None
            turn_finished_at = str(payload["finished_at"]) if payload.get("finished_at") else None
            usage = payload.get("usage")
            agent = payload.get("agent")
            outcome = str(payload.get("outcome"))
            raw_out = payload.get("output_entry")
            output_entry = raw_out if isinstance(raw_out, int) else None
            raw_msgs = payload.get("agent_messages")
            if isinstance(raw_msgs, list):
                agent_messages = [str(m) for m in raw_msgs]
        elif kind == "tool_call" and payload.get("turn_id") == propose_turn_id:
            tool_calls.append(
                {
                    "tool": payload.get("tool"),
                    "outcome": payload.get("outcome"),
                    "duration_ms": payload.get("duration_milliseconds"),
                    "summary": payload.get("result_summary"),
                }
            )
        elif kind == "step_output" and payload.get("turn_id") == propose_turn_id:
            out = payload.get("output")
            if isinstance(out, dict) and out.get("output_kind") == "change_set":
                change_set_id = str(out.get("change_set_id"))
    seconds: float | None = None
    t0, t1 = started_at or requested_at, turn_finished_at or finished_at
    if t0 and t1:
        seconds = round(
            (datetime.fromisoformat(t1) - datetime.fromisoformat(t0)).total_seconds(), 2
        )
    return {
        "propose_turn_id": propose_turn_id,
        "requested_at": requested_at,
        "started_at": started_at,
        "finished_at": finished_at,
        "turn_finished_at": turn_finished_at,
        "duration_seconds": seconds,
        "outcome": outcome,
        "agent": agent,
        "usage": usage,
        "versions_used": versions_used,
        "output_entry": output_entry,
        "change_set_id": change_set_id,
        "tool_call_count": len(tool_calls),
        "tool_calls": tool_calls,
        "agent_messages": agent_messages,
    }


def _checks_summary(cs_view: JsonValue) -> dict[str, JsonValue]:
    checks = at(cs_view, "checks")
    results_summary: list[JsonValue] = []
    for result in each(checks, "results"):
        raw_findings = (
            each(result, "findings") if isinstance(result, dict) and "findings" in result else []
        )
        severities: dict[str, JsonValue] = {}
        kept_findings: list[JsonValue] = []
        for finding in raw_findings:
            sev = (
                str(at(finding, "severity"))
                if isinstance(finding, dict) and "severity" in finding
                else "unknown"
            )
            prev = severities.get(sev)
            severities[sev] = (prev if isinstance(prev, int) else 0) + 1
            if len(kept_findings) < 20 and isinstance(finding, dict):
                kept_findings.append(
                    {
                        "severity": sev,
                        "message": str(finding.get("message", "")),
                        "focus": str(finding.get("focus", "")),
                    }
                )
        results_summary.append(
            {
                "check_id": str(at(result, "check_id")),
                "kind": str(at(result, "kind")),
                "title": str(result["title"])
                if isinstance(result, dict) and result.get("title") is not None
                else None,
                "status": str(at(result, "status")),
                "finding_count": len(raw_findings),
                "severities": severities,
                "findings": kept_findings,
            }
        )
    asserted = checks.get("asserted_triple_count") if isinstance(checks, dict) else None
    inferred = checks.get("inferred_triple_count") if isinstance(checks, dict) else None
    return {
        "status": str(at(checks, "status")),
        "engine": str(at(checks, "engine")),
        "asserted_triple_count": asserted if isinstance(asserted, int) else None,
        "inferred_triple_count": inferred if isinstance(inferred, int) else None,
        "total_checks": len(results_summary),
        "results": results_summary,
    }


def _run_patched_source(session: ApiSession, cs_view: JsonValue, out: Path) -> dict[str, JsonValue]:
    diffs = [i for i in each(cs_view, "items") if at(i, "kind") == "ontology_module"]
    if not diffs:
        return {"patched": False, "reason": "no ontology_module diff in change set"}
    diff = diffs[0]
    old_ref, new_ref = str(at(diff, "old")), str(at(diff, "new"))
    old_turtle = str(at(_get(session, f"/api/content/items/{old_ref}"), "rdf", "turtle"))
    new_turtle = str(at(_get(session, f"/api/content/items/{new_ref}"), "rdf", "turtle"))
    base_graph = _graph(old_turtle)
    head_graph = _graph(new_turtle)
    added: list[JsonValue] = [*sorted(str(t) for t in head_graph.triples - base_graph.triples)]
    removed: list[JsonValue] = [*sorted(str(t) for t in base_graph.triples - head_graph.triples)]
    shipped = released_ontology("dmw-process").turtle.decode("utf-8")
    patched = patched_source(
        shipped,
        base=base_graph,
        head=head_graph,
        syntax=SYNTAX,
        maximum_triples=MAXIMUM_TRIPLES,
        path=PROCESS_PATH,
    )
    if patched is None:
        return {"patched": False, "added_triples": added, "removed_triples": removed}
    unified = "".join(
        difflib.unified_diff(
            shipped.splitlines(keepends=True),
            patched.text.splitlines(keepends=True),
            fromfile=PROCESS_PATH,
            tofile=PROCESS_PATH,
            n=2,
        )
    )
    (out / "patched-dmw-process.diff").write_text(unified, encoding="utf-8")
    relaid: list[JsonValue] = list(patched.relaid)
    return {
        "patched": True,
        "relaid": relaid,
        "added_triples_count": len(added),
        "removed_triples_count": len(removed),
        "added_triples": added,
        "removed_triples": removed,
        "diff_lines": len(unified.splitlines()),
    }


def _audit(session: ApiSession, out: Path) -> None:
    projects = _get(session, "/api/projects")
    assert isinstance(projects, list), projects
    project_id = next(str(at(p, "id")) for p in projects if at(p, "name") == "DMW process ontology")
    dmw_library_id = next(str(at(p, "id")) for p in projects if at(p, "installation_owned") is True)
    base_iri = str(at(_get(session, f"/id/projects/{project_id}"), "iri")).removesuffix(
        f"/projects/{project_id}"
    )

    threads = _get(session, f"/api/projects/{project_id}/threads?limit=50")
    assert isinstance(threads, list), "expected thread list"
    assert threads, "no thread found in rehearsal project"
    thread_id = str(at(threads[0], "thread_id"))
    thread_full = _get(session, f"/api/threads/{thread_id}")
    entries_page = _get(session, f"/api/threads/{thread_id}/entries?limit=200")
    entries = each(entries_page, "entries")
    turn_summary = _agent_turn_summary(entries)

    cs_id = turn_summary["change_set_id"]
    cs_summary: JsonValue = None
    checks_summary: JsonValue = None
    patch_summary: JsonValue = None
    if isinstance(cs_id, str):
        cs_view = _get(session, f"/api/content/change-sets/{cs_id}")
        cs_summary = {
            "change_set_id": cs_id,
            "state": str(at(cs_view, "change_set", "state")),
            "title": str(at(cs_view, "change_set", "title")),
            "head": str(at(cs_view, "head")),
            "item_count": len(each(cs_view, "items")),
        }
        checks_summary = _checks_summary(cs_view)
        patch_summary = _run_patched_source(session, cs_view, out)

    evidence = Evidence()
    collect(evidence, session, (project_id, dmw_library_id), release=[])
    latest = str(at(_get(session, f"/api/projects/{project_id}/content"), "latest_version"))
    content_version = f"{base_iri}/collections/{latest.replace('@', '/versions/')}"

    output_entry = turn_summary["output_entry"]
    output_iri = (
        f"{base_iri}/threads/{thread_id}/entries/{output_entry}"
        if isinstance(output_entry, int)
        else ""
    )
    cs_iri = f"{base_iri}/change-sets/{cs_id}" if isinstance(cs_id, str) else ""

    answers_on_output: dict[str, list[dict[str, str]]] = {}
    answers_on_cs: dict[str, list[dict[str, str]]] = {}
    for name in AUDIT_QUERIES:
        if (QUERIES / f"{name}.rq").exists():
            answers_on_output[name] = (
                evidence.select(name, content_version, [output_iri]) if output_iri else []
            )
            answers_on_cs[name] = evidence.select(name, content_version, [cs_iri]) if cs_iri else []

    a7_adapted_rows: list[dict[str, str]] = []
    if output_iri:
        a7_adapted_rows = _rows(
            evidence.store,
            A7_WITHOUT_ACCEPTANCE.replace("<urn:dmw-audit:result>", f"<{output_iri}>"),
        )

    evidence.save(out / "audit", answers_on_output)
    proj = at(thread_full, "facts", "projection")
    workflow_state = proj.get("workflow") if isinstance(proj, dict) else None
    display_status = proj.get("display_status") if isinstance(proj, dict) else None
    summary: dict[str, JsonValue] = {
        "project_id": project_id,
        "dmw_library_id": dmw_library_id,
        "thread_id": thread_id,
        "display_status": str(display_status) if display_status is not None else None,
        "workflow_state": workflow_state,
        "agent_turn": turn_summary,
        "change_set": cs_summary,
        "checks": checks_summary,
        "patched_source": patch_summary,
        "graphs_collected": len(evidence.graphs),
        "total_quads": len(evidence.store),
        "output_iri": output_iri,
        "change_set_iri": cs_iri,
        "audit_row_counts_on_step_output": {k: len(v) for k, v in answers_on_output.items()},
        "audit_row_counts_on_change_set": {k: len(v) for k, v in answers_on_cs.items()},
        "audit_rows_on_step_output": {k: _json_rows(v) for k, v in answers_on_output.items()},
        "a7_without_acceptance_count": len(a7_adapted_rows),
        "a7_without_acceptance_rows": _json_rows(a7_adapted_rows),
    }
    (out / "rehearsal-summary.json").write_bytes(readable_json_bytes(summary))


if __name__ == "__main__":
    sys.exit(after_walk(_audit))
