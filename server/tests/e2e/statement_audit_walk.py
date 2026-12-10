"""The statement audit over a Run with a real LLM (docs/evaluation/statement-audit/README.md,
"A Run with a real LLM"): the `after` module of
scripts/sandbox_runner/walks/statement-audit-real-llm.json. In that walk, Codex on Ada's paired
PC runs the extract step of "Extraction mode: extract knowledge" in `acceptance_world`, and Ada
confirms and accepts the result in the browser. Then this module reads every graph the server
serves about the project as Ada (`statement_audit.collect`) and runs the evaluation's queries.

    python -m tests.e2e.statement_audit_walk --sandbox-after

What can be known before the Run is checked as sets: where the result came from, the
definition and prompt versions pinned and used, the merges that brought them in and who
covered them, the acceptance, and that no pin mismatch or superseded version is found
(expected/real-llm/). What the LLM stated, which LLM ran and the other answers are kept as
they are, not judged. Fictional people and texts only."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.public.project import CheckedGraph
from dmw.kernel.json_forms import readable_json_bytes
from tests.e2e.acceptance_demo import PROJECT
from tests.e2e.extraction_script import EXTRACTION_WORKFLOW
from tests.e2e.sandbox_seed import after_walk
from tests.e2e.statement_audit import EXPECTED, QUERIES, Evidence, as_rows, collect, expected
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.e2e.sandbox_seed import ApiSession
    from tests.e2e.statement_audit import Row

REAL_LLM: Final = EXPECTED / "real-llm"
PROCESS_ITEMS: Final = Path(__file__).resolve().parents[2] / "seed" / "processes" / "items"
CHECKED: Final = (
    "a2-step-run",
    "a3-definition",
    "a4-pins",
    "a7-reviews",
    "a9-acceptance",
    "fa-pin-mismatch",
    "fc-superseded",
)
"""The queries whose answer is known before the Run; the others are reported as they are."""


def audit(session: ApiSession, out: Path) -> None:
    """The evidence and every answer into `out/audit`, each checked query's verdict into
    `out/checks.json`; AssertionError if a checked answer differs from its expected set."""
    project = next(
        str(at(p, "id")) for p in _listed_at(session, "/api/projects") if at(p, "name") == PROJECT
    )
    (result,) = (r for r in _extractions(session, project) if at(r, "state") == "accepted")
    evidence = Evidence()
    answers: dict[str, list[dict[str, str]]] = {}
    checks: dict[str, JsonValue] = {}
    try:
        collect(evidence, session, (project,), release=[str(at(result, "source"))])
        values = _values(session, project, result)
        latest = str(at(_get(session, f"/api/projects/{project}/content"), "latest_version"))
        content_version = f"{values['base']}/collections/{latest.replace('@', '/versions/')}"
        names = sorted(path.stem for path in QUERIES.glob("*.rq"))
        answers = {
            name: evidence.select(name, content_version, [values["result"]]) for name in names
        }
        for name in CHECKED:
            wanted = _reviews(values) if name == "a7-reviews" else _expected(name, values)
            got = as_rows(_about_the_run(answers[name], values))
            checks[name] = {"missing": _listed(wanted - got), "unexpected": _listed(got - wanted)}
    finally:
        evidence.save(out / "audit", answers)
        (out / "checks.json").write_bytes(readable_json_bytes(checks))
    failed = [name for name, found in checks.items() if found != {"missing": [], "unexpected": []}]
    assert not failed, f"checked answers differ from their expected sets: {failed}"


def _values(session: ApiSession, project: str, result: JsonValue) -> dict[str, str]:
    """What the expected answers name, read from the API and the repository's process seed,
    apart from any graph."""
    base = str(at(_get(session, f"/id/projects/{project}"), "iri")).removesuffix(
        f"/projects/{project}"
    )
    origin_thread, entry = _agent_request_entry(session, result)
    run = f"{base}/threads/{origin_thread}"
    workflow = _get(session, f"/api/projects/{project}/content/items/by-id/{EXTRACTION_WORKFLOW}")
    seeded = _seed("workflows", EXTRACTION_WORKFLOW)
    definition = next(
        str(at(s, "step")) for s in each(seeded, "steps") if at(s, "key") == "extract"
    )
    ada = at(_get(session, "/api/accounts/sessions/current"), "user", "id")
    step = _seed("steps", definition.split("@")[0])
    return {
        "base": base,
        "result": str(at(result, "iri")),
        "run": run,
        "step_run": f"{run}/steps/extract/runs/{entry}",
        "workflow": _version_iri(base, str(at(workflow, "reference"))),
        "definition": _version_iri(base, definition),
        "prompt": _version_iri(base, str(at(step, "prompt"))),
        "read": " ".join(_read_versions(session, project, base, step)),
        "ada": f"{base}/users/{ada}",
        **_introduced(session, project, base),
    }


def _agent_request_entry(session: ApiSession, result: JsonValue) -> tuple[str, int]:
    """The generating extract step's thread ID and request entry, following `reviewed_output`
    on `human_review` results and `revises` on `carried_forward` results."""
    current = result
    while True:
        kind = at(current, "facts", "generation", "kind")
        if kind == "human_review":
            earlier = at(current, "facts", "generation", "reviewed_output")
        elif kind == "carried_forward":
            earlier = at(current, "facts", "generation", "revises")
        else:
            break
        assert isinstance(earlier, str), earlier
        thread, number = earlier.split("#")
        current = _get(session, f"/api/knowledge-data/extractions/{thread}/{number}")
    entry = at(current, "facts", "generation", "request_entry")
    assert isinstance(entry, int), entry
    origin_thread = str(at(current, "source")).split("#")[0]
    return origin_thread, entry


def _reviews(values: dict[str, str]) -> set[Row]:
    """A7's expected answer: each version the step ran, pinned or placed it by, and each item
    version its definition's selectors read (`_read_versions`, at the latest content version),
    brought in by the merge that made it new, which Ada merged alone before the Run started,
    covering it by the merge itself. Known before the Run, never taken from another answer."""
    versions = {values["definition"], values["prompt"], values["workflow"], *values["read"].split()}
    return {
        tuple(
            sorted(
                {
                    "result": values["result"],
                    "version": version,
                    "changeSet": values.get(version, "no merge made it new"),
                    "mergedBy": values["ada"],
                    "coverage": '"merge"',
                    "coveredBy": values["ada"],
                    "coveredBeforeRun": '"true"^^xsd:boolean',
                }.items()
            )
        )
        for version in versions
    }


def _read_versions(session: ApiSession, project: str, base: str, step: JsonValue) -> list[str]:
    """The item version IRIs a step definition's placeholders read: `item` selectors by ID and
    `ontology_terms` selectors' domain ontology modules (plus `annotation_properties_from` if
    named), read from the API at the latest content version."""
    placeholders = at(step, "placeholders")
    assert isinstance(placeholders, dict)
    items_path = f"/api/projects/{project}/content/items/by-id"
    versions: set[str] = set()
    for placeholder in placeholders.values():
        if not isinstance(placeholder, dict):
            continue
        selector = placeholder.get("selector")
        if not isinstance(selector, dict):
            continue
        kind = selector.get("kind")
        if kind == "item":
            item_id = str(at(selector, "item", "item"))
            reference = str(at(_get(session, f"{items_path}/{item_id}"), "reference"))
            versions.add(_version_iri(base, reference))
        elif kind == "ontology_terms":
            selected = selector.get("modules", [])
            assert isinstance(selected, list), selected
            allowed = {str(module) for module in selected}
            listing = _get(session, f"/api/projects/{project}/content/ontology/terms")
            for module in each(listing, "modules"):
                if at(module, "graph") != CheckedGraph.MODEL or at(module, "library") is not None:
                    continue
                if allowed and str(at(module, "item_id")) not in allowed:
                    continue
                versions.add(_version_iri(base, str(at(module, "reference"))))
            props = selector.get("annotation_properties_from")
            if isinstance(props, str):
                reference = str(at(_get(session, f"{items_path}/{props}"), "reference"))
                versions.add(_version_iri(base, reference))
    return sorted(versions)


def _about_the_run(rows: list[dict[str, str]], values: dict[str, str]) -> list[dict[str, str]]:
    """The rows about the walk's Run: the queries over every step run or result (FA, FC)
    also answer for the world's staged Runs, whose agent was the fake connector."""
    return [
        row
        for row in rows
        if row.get("result", values["result"]) == values["result"]
        and row.get("stepRun", values["step_run"]).startswith(values["run"] + "/")
    ]


def _expected(name: str, values: dict[str, str]) -> set[Row]:
    return expected(name, values, REAL_LLM)


def _listed(rows: set[Row]) -> JsonValue:
    return [dict(row) for row in sorted(rows)]


def _introduced(session: ApiSession, project: str, base: str) -> dict[str, str]:
    """For each item version a merged change set of the project made new, that change set."""
    introduced: dict[str, str] = {}
    path = f"/api/projects/{project}/content/change-sets?state=merged&limit=500"
    for change_set in _listed_at(session, path):
        identifier = str(at(change_set, "change_set_id"))
        for item in each(_get(session, f"/api/content/change-sets/{identifier}"), "items"):
            if (new := at(item, "new")) is not None:
                introduced[_version_iri(base, str(new))] = f"{base}/change-sets/{identifier}"
    return introduced


def _extractions(session: ApiSession, project: str) -> list[JsonValue]:
    listing = _get(session, f"/api/projects/{project}/knowledge-data/extractions")
    found = []
    for summary in each(listing, "items"):
        thread, number = str(at(summary, "source")).split("#")
        found.append(_get(session, f"/api/knowledge-data/extractions/{thread}/{number}"))
    return found


def _seed(folder: str, item_id: str) -> JsonValue:
    for path in (PROCESS_ITEMS / folder).glob("*.json"):
        content: JsonValue = json.loads(path.read_bytes())
        if isinstance(content, dict) and content.get("item_id") == item_id:
            return content
    raise AssertionError(item_id)


def _version_iri(base: str, reference: str) -> str:
    item, version = reference.split("@")
    return f"{base}/items/{item}/versions/{version}"


def _listed_at(session: ApiSession, path: str) -> list[JsonValue]:
    listing = _get(session, path)
    assert isinstance(listing, list), path
    return listing


def _get(session: ApiSession, path: str) -> JsonValue:
    response = session.client.get(path, headers=session.headers)
    assert response.status_code == 200, (path, response.status_code)
    answer: JsonValue = response.json()
    return answer


if __name__ == "__main__":
    sys.exit(after_walk(audit))
