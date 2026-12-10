"""The statement audit over three Runs with a real LLM on the Repertorium Germanicum (RG) seed
project (docs/evaluation/statement-audit/README.md, "Repertorium Germanicum (RG)"): the `after`
module of scripts/sandbox_runner/walks/statement-audit-rg.json.

In that walk, Codex (`gpt-6.1-sol`) on Ada's paired PC runs RG's own Workflow
"Extract a regest's instance data with the extraction profile" on three real RG regests of
distinct shape chosen by a rule fixed before the run (10300575, 10701838, 10403762), and Ada
accepts each result in the browser. Then this module reads every graph the server serves about
the RG project and its pinned DMW library (`statement_audit.collect`) and runs the thirteen
unchanged evaluation queries.

    python -m tests.e2e.statement_audit_walk_rg --sandbox-after

What can be known before the Run is checked as sets (expected/real-llm-rg/ and the `extract`
step's own pins and role selectors for A7). What the LLM stated, which LLM ran and the other
answers are kept as they are, not judged. Sandbox accounts stay fictional."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.public.project import CheckedGraph
from dmw.content.public.versioning import ChangeSetEvent
from dmw.kernel.json_forms import readable_json_bytes
from tests.e2e.sandbox_seed import after_walk
from tests.e2e.statement_audit import EXPECTED, QUERIES, Evidence, as_rows, collect, expected
from tests.e2e.statement_audit_walk import (
    CHECKED,
    _agent_request_entry,
    _extractions,
    _get,
    _listed,
    _listed_at,
    _version_iri,
)
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.e2e.sandbox_seed import ApiSession
    from tests.e2e.statement_audit import Row

PROJECT: Final = "RG"
RG_EXTRACTION_WORKFLOW: Final = "01a22fb1-c128-7108-8e5f-a00b920dbbf4"
"""Extract a regest's instance data with the extraction profile (seed-rg-demo)."""
EXPECTED_REGEST_KEYS: Final = ("10300575", "10701838", "10403762")
"""The three regests fixed by the pre-run rule (docs/evaluation/statement-audit/README.md)."""
REAL_LLM_RG: Final = EXPECTED / "real-llm-rg"
RG_SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "rg"
RG_DEMO_ITEMS: Final = RG_SEED / "rg-derived" / "rg-demo-examples" / "items"
RG_BINDINGS_FILE: Final = RG_SEED / "items" / "artifacts" / "rg-bindings.json"
SKILL_PROFILE_ID: Final = "01a22cff-95df-7752-a465-42b6ad2cbc33"
SKILL_VITAE_ID: Final = "01a1a362-d9a7-721c-b2c5-e7d70c2c49df"


def audit(session: ApiSession, out: Path) -> None:
    """The evidence and every answer into `out/audit`, each checked query's verdict into
    `out/checks.json`; AssertionError if fewer than the expected accepted results exist or if a
    checked answer differs from its expected set."""
    projects = _listed_at(session, "/api/projects")
    project = next(str(at(p, "id")) for p in projects if at(p, "name") == PROJECT)
    library = next(str(at(p, "id")) for p in projects if at(p, "installation_owned") is True)
    accepted = sorted(
        (r for r in _extractions(session, project) if at(r, "state") == "accepted"),
        key=lambda r: str(at(r, "source")),
    )
    evidence = Evidence()
    answers: dict[str, list[dict[str, str]]] = {}
    checks: dict[str, JsonValue] = {}
    try:
        if not accepted:
            message = "no accepted RG extractions found"
            raise AssertionError(message)
        collect(
            evidence,
            session,
            (project, library),
            release=[str(at(r, "source")) for r in accepted],
        )
        shared, introduced = _shared_values(session, project, library)
        per_result = [_result_values(session, r, shared) for r in accepted]
        latest = str(at(_get(session, f"/api/projects/{project}/content"), "latest_version"))
        content_version = f"{shared['base']}/collections/{latest.replace('@', '/versions/')}"
        names = sorted(path.stem for path in QUERIES.glob("*.rq"))
        result_iris = [values["result"] for values in per_result]
        answers = {name: evidence.select(name, content_version, result_iris) for name in names}
        for name in CHECKED:
            wanted: set[Row] = set()
            for values in per_result:
                wanted |= (
                    _reviews(values, introduced)
                    if name == "a7-reviews"
                    else expected(name, values, REAL_LLM_RG)
                )
            got = as_rows(_about_the_runs(answers[name], per_result))
            checks[name] = {"missing": _listed(wanted - got), "unexpected": _listed(got - wanted)}
    finally:
        evidence.save(out / "audit", answers)
        (out / "checks.json").write_bytes(readable_json_bytes(checks))
    assert len(accepted) == len(EXPECTED_REGEST_KEYS), (
        f"expected {len(EXPECTED_REGEST_KEYS)} accepted RG results, got {len(accepted)}"
    )
    failed = [name for name, found in checks.items() if found != {"missing": [], "unexpected": []}]
    assert not failed, f"checked answers differ from their expected sets: {failed}"


def _shared_values(
    session: ApiSession, project: str, library: str
) -> tuple[dict[str, str], dict[str, tuple[str, str]]]:
    """What the expected answers name across all RG Runs, read from the API and the repository's
    RG seed files, apart from any RDF graph."""
    base = str(at(_get(session, f"/id/projects/{project}"), "iri")).removesuffix(
        f"/projects/{project}"
    )
    workflow = _get(
        session, f"/api/projects/{project}/content/items/by-id/{RG_EXTRACTION_WORKFLOW}"
    )
    seeded_workflow = _rg_demo_seed("workflows", RG_EXTRACTION_WORKFLOW)
    definition = next(
        str(at(s, "step")) for s in each(seeded_workflow, "steps") if at(s, "key") == "extract"
    )
    step = _rg_demo_seed("steps", definition.split("@")[0])
    skills = {str(at(s, "skill")).split("@")[0]: str(at(s, "skill")) for s in each(step, "skills")}
    ada = at(_get(session, "/api/accounts/sessions/current"), "user", "id")
    introduced = _introduced(session, (project, library), base)
    shared = {
        "base": base,
        "workflow": _version_iri(base, str(at(workflow, "reference"))),
        "definition": _version_iri(base, definition),
        "prompt": _version_iri(base, str(at(step, "prompt"))),
        "agent_instructions": _version_iri(base, str(at(step, "agent_instructions"))),
        "skill_profile": _version_iri(base, skills[SKILL_PROFILE_ID]),
        "skill_vitae": _version_iri(base, skills[SKILL_VITAE_ID]),
        "read": " ".join(_read_versions(session, project, base, step)),
        "ada": f"{base}/users/{ada}",
    }
    return shared, introduced


def _result_values(
    session: ApiSession, result: JsonValue, shared: dict[str, str]
) -> dict[str, str]:
    origin_thread, entry = _agent_request_entry(session, result)
    run = f"{shared['base']}/threads/{origin_thread}"
    return {
        **shared,
        "result": str(at(result, "iri")),
        "run": run,
        "step_run": f"{run}/steps/extract/runs/{entry}",
    }


def _reviews(values: dict[str, str], introduced: dict[str, tuple[str, str]]) -> set[Row]:
    """A7's expected answer for one RG result: each version the step ran, pinned (`prompt`,
    `agent_instructions`, `skills`), or placed it by (`workflow`), and each item version its
    definition's selectors read (`_read_versions`), introduced by its merge and covered by that
    merge before the Run."""
    versions = {
        values["definition"],
        values["prompt"],
        values["agent_instructions"],
        values["skill_profile"],
        values["skill_vitae"],
        values["workflow"],
        *values["read"].split(),
    }
    rows: set[Row] = set()
    for version in versions:
        change_set, merged_by = introduced.get(version, ("no merge made it new", values["ada"]))
        rows.add(
            tuple(
                sorted(
                    {
                        "result": values["result"],
                        "version": version,
                        "changeSet": change_set,
                        "mergedBy": merged_by,
                        "coverage": '"merge"',
                        "coveredBy": merged_by,
                        "coveredBeforeRun": '"true"^^xsd:boolean',
                    }.items()
                )
            )
        )
    return rows


def _read_versions(session: ApiSession, project: str, base: str, step: JsonValue) -> list[str]:
    """The item version IRIs a step definition's placeholders read: `item` selectors by ID or
    bound RG role, and `ontology_terms` selectors' domain ontology modules, read at latest."""
    placeholders = at(step, "placeholders")
    assert isinstance(placeholders, dict)
    roles = _rg_roles()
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
            target = at(selector, "item")
            assert isinstance(target, dict), target
            if "item" in target:
                item_id = str(target["item"])
            elif "role" in target:
                item_id = roles[str(target["role"])]
            else:
                raise AssertionError(target)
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


def _about_the_runs(
    rows: list[dict[str, str]], per_result: list[dict[str, str]]
) -> list[dict[str, str]]:
    result_set = {v["result"] for v in per_result}
    run_prefixes = tuple(f"{v['run']}/" for v in per_result)
    return [
        row
        for row in rows
        if ("result" not in row or row["result"] in result_set)
        and ("stepRun" not in row or row["stepRun"].startswith(run_prefixes))
    ]


def _introduced(
    session: ApiSession, projects: tuple[str, ...], base: str
) -> dict[str, tuple[str, str]]:
    """For each item version a merged change set made new across `projects`, its change set IRI
    and the IRI of the curator/installation user who merged it."""
    introduced: dict[str, tuple[str, str]] = {}
    for owner in projects:
        path = f"/api/projects/{owner}/content/change-sets?state=merged&limit=500"
        for change_set in _listed_at(session, path):
            identifier = str(at(change_set, "change_set_id"))
            view = _get(session, f"/api/content/change-sets/{identifier}")
            merged_by = next(
                f"{base}/users/{at(entry, 'actor')}"
                for entry in each(view, "change_set", "history")
                if at(entry, "event") == ChangeSetEvent.MERGE
            )
            for item in each(view, "items"):
                if (new := at(item, "new")) is not None:
                    introduced[_version_iri(base, str(new))] = (
                        f"{base}/change-sets/{identifier}",
                        merged_by,
                    )
    return introduced


def _rg_roles() -> dict[str, str]:
    bindings: JsonValue = json.loads(RG_BINDINGS_FILE.read_bytes())
    raw = at(bindings, "content", "roles")
    assert isinstance(raw, dict), raw
    return {str(role): str(item_id) for role, item_id in raw.items()}


def _rg_demo_seed(folder: str, item_id: str) -> JsonValue:
    for path in (RG_DEMO_ITEMS / folder).glob("*.json"):
        content: JsonValue = json.loads(path.read_bytes())
        if isinstance(content, dict) and content.get("item_id") == item_id:
            return content
    raise AssertionError(item_id)


if __name__ == "__main__":
    sys.exit(after_walk(audit))
