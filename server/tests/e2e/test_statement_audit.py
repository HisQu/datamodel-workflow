"""The statement audit of the ESWC evaluation (docs/evaluation/statement-audit/README.md).

A real Run through the server extracts Ortwin's invented vita and a curator accepts it
(`extracted_world`: Extraction (new), its unit Run's agent turns answered by the fake
connector). Then a second curator joins; a change that adds a SHACL violation and a tool
change without a second approval are refused by the merge service; the tool change merges once
the second curator approves; the project's corpus description prompt is changed in a reviewed
change set; a second Run extracts Balduin's invented vita under the new prompt and it is
accepted. The SPARQL queries of the evaluation then run over every graph the server serves,
and each answer must equal its expected answer exactly, as a set of rows. Fictional data
only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts.domain.permission_sets import SystemGroup
from dmw.content.public.process import BuiltinToolRef
from dmw.kernel.json_forms import readable_json_bytes, readable_json_text
from dmw.seeding import DmwApiClient
from tests.api.account_signup import signed_in_invitee
from tests.api.project_groups import curate_kind, project_group_id, set_merge_rows
from tests.api.routes.data.test_instance_data_routes import _statement
from tests.content.reviews.test_executable_merge_rule_routes import _tool
from tests.content.reviews.test_shape_blocks import MONKS_HAVE_NAMES, _example
from tests.e2e.acceptance_demo import Demo, answer, completed, go_live, run_when_due, step_outputs
from tests.e2e.library_project import EXAMPLE, OWN_ITEMS, current_connector
from tests.e2e.statement_audit import (
    QUERIES,
    Evidence,
    as_rows,
    collect,
    evidence_directory,
    expected,
    mutated_run,
)
from tests.e2e.test_library_redesign_knowledge_runs import (
    EXTRACTION,
    INTENT,
    UNIT,
    _examples_ranked,
    _start_on,
    _submit,
    _two_vitae,
    _unit_start,
)
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue

    from dmw.data.knowledge.domain.run_facts import RunFacts, StepRunFacts
    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

CORPUS_DESCRIPTION: Final = next(i for i in OWN_ITEMS if i.role == "corpus_description")
"""The project's corpus description, a prompt the extracting agent reads by its role."""
GUIDELINE: Final = next(i for i in OWN_ITEMS if i.role == "annotation_guideline")
SECOND_CURATOR: Final = "bo.fictional@example.invalid"
BALDUIN: Final = 'entity:balduin a ex:Person ; ex:name "Balduin Nirgendmann" .'
LIBRARY_ITEMS: Final = Path(__file__).resolve().parents[2] / "seed" / "library" / "items"
FORGED: Final = "abad1dea" * 5
"""A version no item has: what case (a) puts in place of a recorded one."""


def test_the_audit_traces_accepted_statements_and_finds_what_is_wrong(
    extracted_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    world = extracted_world
    api = DmwApiClient(TestClientTransport(world.client))
    ada = api.log_in(CURATOR_EMAIL, PASSWORD).id
    library = seeded_library.library_project_id
    corpus_v1 = api.item_reference(world.project_id, CORPUS_DESCRIPTION.item_id)
    responses: dict[str, JsonValue] = {}
    evidence = Evidence()
    answers: dict[str, list[dict[str, str]]] = {}
    try:
        changes, bo_id = _refused_and_reviewed_changes(world, responses)
        corpus_v2 = api.item_reference(world.project_id, CORPUS_DESCRIPTION.item_id)
        _extract_and_accept_balduin(world, api, library)
        accepted = [r for r in _extractions(world) if at(r, "state") == "accepted"]
        members = [str(at(record, "source")) for record in accepted]
        collect(evidence, world, (world.project_id, library), release=members)
        base = _base(world)
        guideline = api.item_reference(world.project_id, GUIDELINE.item_id)
        example = api.item_reference(world.project_id, EXAMPLE.item_id)
        values = {
            "base": base,
            "ada": f"{base}/users/{ada}",
            "bo": f"{base}/users/{bo_id}",
            "corpus_v1": _version_iri(base, str(corpus_v1)),
            "corpus_v2": _version_iri(base, str(corpus_v2)),
            "guideline": _version_iri(base, str(guideline)),
            "example": _version_iri(base, str(example)),
            "unit_workflow": _version_iri(base, str(api.item_reference(library, UNIT))),
            **_library_pins(base),
            **{name: f"{base}/change-sets/{identifier}" for name, identifier in changes.items()},
            **_results(world, base, accepted),
        }
        values |= _introduced_by(world, (world.project_id, library), values)
        latest = api.project_content(world.project_id).latest_version
        content_version = f"{base}/collections/{latest.replace('@', '/versions/')}"
        names = sorted(path.stem for path in QUERIES.glob("*.rq"))
        results = (values["ortwin"], values["balduin"])
        answers = {name: evidence.select(name, content_version, results) for name in names}
        answers |= _mutations(world, evidence, values)
        mismatches = {
            name: {
                "missing": sorted(expected(name, values) - as_rows(rows)),
                "unexpected": sorted(as_rows(rows) - expected(name, values)),
            }
            for name, rows in answers.items()
            if as_rows(rows) != expected(name, values)
        }
    finally:
        out = evidence_directory(tmp_path) / "audit"
        out.mkdir(parents=True, exist_ok=True)
        (out / "responses.json").write_bytes(readable_json_bytes(responses))
        evidence.save(out, answers)
    assert at(responses, "shacl_refusal", "code") == "merge_blocked_by_shape_violations"
    assert at(responses, "shacl_refusal", "details", "introduced_count") == 1
    assert at(responses, "tool_refusal", "code") == "review_approvals_missing"
    assert at(responses, "shacl_change_provenance", "status") == 404, "never merged: no graph"
    assert mismatches == {}, readable_json_text(mismatches)


def _second_curator(world: ApiWorld) -> tuple[dict[str, str], str]:
    """The project asks for review of executable work (`only_when_alone`; the default is
    `allowed` since 14 Dec), and Bo joins as a contributor who curates prompts and tools: from
    now on an author's own approval of executable work no longer counts."""
    client, ada, project = world.client, world.headers, world.project_id
    set_merge_rows(client, ada, project, "only_when_alone", "executable")
    group = project_group_id(client, ada, project, SystemGroup.CONTRIBUTORS)
    bo, bo_id = signed_in_invitee(client, ada, SECOND_CURATOR, "Bo Fictional", [group])
    for kind in ("prompt", "tool"):
        curate_kind(client, ada, project, bo_id, kind)
    return bo, bo_id


def _refused_and_reviewed_changes(
    world: ApiWorld, responses: dict[str, JsonValue]
) -> tuple[dict[str, str], str]:
    """(b) A change that adds a SHACL violation, refused while Ada is the project's only
    member; once Bo joins, a tool change its author merges alone, refused, then merged once
    Bo approved it. (c) The corpus description changed, approved by Bo and merged. The change
    set IDs by name, and Bo's account ID; each refusal into `responses`."""
    shapes: JsonValue = {"kind": "shapes", "name": "Monks have names", "turtle": MONKS_HAVE_NAMES}
    monk = _example("A nameless monk", "ex:gerold a ex:Monk .").model_dump(mode="json")
    nameless: JsonValue = [
        {"operation": "create", "content": shapes},
        {"operation": "create", "content": monk},
    ]
    shacl, head = _propose(world, "A nameless monk", nameless)
    responses["shacl_refusal"] = _merge(world, shacl, head, expected_status=409)
    provenance = world.client.get(
        f"/id/change-sets/{shacl}/provenance",
        headers={**world.headers, "Accept": "application/n-quads"},
    )
    responses["shacl_change_provenance"] = {"status": provenance.status_code}
    bo, bo_id = _second_curator(world)
    tool_change, head = _propose(world, "A fictional tool", [_tool("fictional_audit_tool")])
    responses["tool_refusal"] = _merge(world, tool_change, head, expected_status=409)
    _approve(world, bo, tool_change, head)
    _merge(world, tool_change, head, expected_status=200)
    content = {**CORPUS_DESCRIPTION.content, "text": "An invented register of clerics, in Latin."}
    replace: JsonValue = [
        {"operation": "replace", "item_id": CORPUS_DESCRIPTION.item_id, "content": content}
    ]
    prompt_change, head = _propose(world, "Say the register's language", replace)
    _approve(world, bo, prompt_change, head)
    _merge(world, prompt_change, head, expected_status=200)
    changes = {"tool_change": tool_change, "prompt_change": prompt_change, "shacl_change": shacl}
    return changes, bo_id


def _extract_and_accept_balduin(world: ApiWorld, api: DmwApiClient, library: str) -> None:
    """A second vita, Balduin's, imported, extracted by the same library Workflow under the
    changed corpus description, and accepted by Ada, as `extract_a_vita` runs Ortwin's."""
    (ortwin,) = (r for r in _extractions(world) if at(r, "state") == "accepted")
    corpus = str(at(ortwin, "facts", "generation", "corpus_version"))
    demo = Demo(world, api, world.project_id, corpus, str(at(ortwin, "facts", "document")))
    corpus_version, vitae = _two_vitae(demo)
    ranking: list[JsonValue] = [
        {"ref": demo.reference(EXAMPLE.item_id), "score": 0.91, "refers_to": "item"}
    ]
    extraction = api.item_reference(library, EXTRACTION)
    assert extraction is not None
    with current_connector(world) as connector:
        thread = _start_on(demo, extraction, "Extract Balduin's vita", corpus_version, vitae[1:])
        go_live(demo, thread)
        answer(demo, thread, "intent", comment=INTENT)
        planned = step_outputs(demo, thread, "plan")
        answer(demo, thread, "review_plan", result=planned["plan"], comment="One unit.")
        run_when_due(demo, thread, "run_units")
        extract = _examples_ranked(demo, connector, _unit_start(demo, connector, thread), ranking)
        _submit(demo, connector, extract, [_statement(BALDUIN, "head", "Balduin Nirgendmann")])
        answer(demo, thread, "review_vita", choice="accept", comment="The vita is complete.")
        completed(demo, thread)


def _mutations(
    world: ApiWorld, evidence: Evidence, values: dict[str, str]
) -> dict[str, list[dict[str, str]]]:
    """(a) The pin-mismatch query over two altered records of Ortwin's unit Run, each written
    by DMW's own run writer from the Run's recorded facts with one fact changed: the extract
    step ran another definition version; the eligible-examples step used another version of
    its tool. The forged versions join `values`."""
    thread = values["ortwin_run"].rsplit("/", 1)[1]
    values["forged_definition"] = values["extract_definition"].rsplit("/", 1)[0] + f"/{FORGED}"
    values["forged_tool"] = values["eligible_tool"].rsplit("/", 1)[0] + f"/{FORGED}"
    tool, forged_tool = _ref(values["eligible_tool"]), _ref(values["forged_tool"])

    def other_definition(step: StepRunFacts) -> StepRunFacts:
        return step.model_copy(update={"step": _ref(values["forged_definition"])})

    def other_tool(step: StepRunFacts) -> StepRunFacts:
        entry = step.request.split("#")[1]
        values["ortwin_eligible_step_run"] = (
            f"{values['ortwin_run']}/steps/{step.step_key}/runs/{entry}"
        )
        used = tuple(forged_tool if version == tool else version for version in step.versions_used)
        return step.model_copy(update={"versions_used": used})

    answers = {}
    for name, key, change in (
        ("fa-pin-mismatch-definition", "extract", other_definition),
        ("fa-pin-mismatch-tool", "examples.eligible", other_tool),
    ):
        graph, body = mutated_run(world, thread, _changed_step(key, change))
        answers[name] = evidence.replaced(graph, body).select("fa-pin-mismatch")
    return answers


def _changed_step(
    key: str, change: Callable[[StepRunFacts], StepRunFacts]
) -> Callable[[RunFacts], RunFacts]:
    def changed(facts: RunFacts) -> RunFacts:
        steps = tuple(change(s) if s.step_key == key else s for s in facts.step_runs)
        assert steps != facts.step_runs, key
        return facts.model_copy(update={"step_runs": steps})

    return changed


def _ref(iri: str) -> str:
    """The version reference an item version IRI names."""
    item, version = iri.split("/items/")[1].split("/versions/")
    return f"{item}@{version}"


def _version_iri(base: str, reference: str) -> str:
    item, version = reference.split("@")
    return f"{base}/items/{item}/versions/{version}"


def _collection_version_iri(base: str, reference: str) -> str:
    collection, commit = reference.split("@")
    return f"{base}/collections/{collection}/versions/{commit}"


def _library_pins(base: str) -> dict[str, str]:
    """What the repository's library files pin: the unit Workflow's extract, context and
    examples steps, the examples sub-workflow, and the prompt and tools they pin."""
    workflow = _seed(UNIT, "workflows")
    steps = each(workflow, "steps")
    extract = next(str(at(s, "step")) for s in steps if at(s, "key") == "extract")
    context = next(str(at(s, "step")) for s in steps if at(s, "key") == "context")
    examples = next(str(at(s, "workflow")) for s in steps if at(s, "key") == "examples")
    example_steps = each(_seed(examples.split("@")[0], "workflows"), "steps")
    eligible = next(str(at(s, "step")) for s in example_steps if at(s, "key") == "eligible")
    rank = next(str(at(s, "step")) for s in example_steps if at(s, "key") == "rank")
    prompt = str(at(_seed(extract.split("@")[0], "steps"), "prompt"))
    context_tool = BuiltinToolRef.parse(str(at(_seed(context.split("@")[0], "steps"), "tool")))
    eligible_tool = str(at(_seed(eligible.split("@")[0], "steps"), "tool"))
    rank_tool = str(at(_seed(rank.split("@")[0], "steps"), "tool"))
    return {
        "extract_definition": _version_iri(base, extract),
        "extract_prompt": _version_iri(base, prompt),
        "context_definition": _version_iri(base, context),
        "context_builtin": f"{base}/builtin-tools/{context_tool.name}/{context_tool.version}",
        "examples_workflow": _version_iri(base, examples),
        "eligible_definition": _version_iri(base, eligible),
        "eligible_tool": _version_iri(base, eligible_tool),
        "rank_definition": _version_iri(base, rank),
        "rank_tool": _version_iri(base, rank_tool),
    }


def _seed(item_id: str, folder: str) -> dict[str, JsonValue]:
    for path in (LIBRARY_ITEMS / folder).glob("*.json"):
        content: dict[str, JsonValue] = json.loads(path.read_text("utf-8"))
        if content.get("item_id") == item_id:
            return content
    raise AssertionError(item_id)


def _results(world: ApiWorld, base: str, accepted: list[dict[str, JsonValue]]) -> dict[str, str]:
    """Each accepted result's IRI, Run, step runs, agent turn and head segment, as the
    result's API description and Thread entries name them, by vita."""
    values: dict[str, str] = {}
    for record in accepted:
        name = "ortwin" if "Ortwin" in str(at(record, "facts")) else "balduin"
        thread = str(at(record, "source")).split("#")[0]
        generation = at(record, "facts", "generation")
        runs = f"{base}/threads/{thread}"
        document = _version_iri(base, str(at(record, "facts", "document")))
        listed = world.client.get(f"/api/threads/{thread}/entries", headers=world.headers)
        assert listed.status_code == 200, listed.text
        step_runs = {
            str(at(entry, "payload", "step_key")): (
                f"{runs}/steps/{at(entry, 'payload', 'step_key')}/runs/{at(entry, 'number')}"
            )
            for entry in each(listed.json(), "entries")
            if at(entry, "payload", "kind") in {"turn_requested", "tool_turn_requested"}
            and at(entry, "payload", "step_key") is not None
        }
        values |= {
            name: str(at(record, "iri")),
            f"{name}_run": runs,
            f"{name}_step_run": f"{runs}/steps/extract/runs/{at(generation, 'request_entry')}",
            f"{name}_eligible_step_run": step_runs["examples.eligible"],
            f"{name}_rank_step_run": step_runs["examples.rank"],
            f"{name}_context_step_run": step_runs["context"],
            f"{name}_turn": f"{runs}/turns/{at(generation, 'turn_id')}",
            f"{name}_document": document,
            f"{name}_segment": f"{document}/segments/head",
            f"{name}_corpus": _collection_version_iri(base, str(at(generation, "corpus_version"))),
        }
    assert {"ortwin", "balduin"} <= values.keys(), values
    return values


def _introduced_by(
    world: ApiWorld, projects: tuple[str, str], values: dict[str, str]
) -> dict[str, str]:
    """For each audited version in `values`, the merged change set whose API view lists it as
    the new version of its item (`cs_<name>`): who introduced it, as module B records it; and
    the tool version the tool change introduced (`tool_version`)."""
    introduced: dict[str, str] = {}
    for project in projects:
        merged = world.client.get(
            f"/api/projects/{project}/content/change-sets?state=merged&limit=500",
            headers=world.headers,
        )
        assert merged.status_code == 200, merged.text
        for change_set in merged.json():
            identifier = str(at(change_set, "change_set_id"))
            view = world.client.get(f"/api/content/change-sets/{identifier}", headers=world.headers)
            assert view.status_code == 200, view.text
            for item in each(view.json(), "items"):
                if (new := at(item, "new")) is not None:
                    introduced[_version_iri(values["base"], str(new))] = identifier
    names = (
        "extract_definition",
        "extract_prompt",
        "context_definition",
        "examples_workflow",
        "eligible_definition",
        "eligible_tool",
        "rank_definition",
        "rank_tool",
        "unit_workflow",
        "guideline",
        "example",
        "corpus_v1",
    )
    tool_change = values["tool_change"].rsplit("/", 1)[-1]
    (tool,) = (version for version, change in introduced.items() if change == tool_change)
    return {
        f"cs_{name}": f"{values['base']}/change-sets/{introduced[values[name]]}" for name in names
    } | {"tool_version": tool}


def _extractions(world: ApiWorld) -> list[dict[str, JsonValue]]:
    """Every extraction result of the project, as its API description gives it."""
    client, headers = world.client, world.headers
    listing = client.get(
        f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=headers
    )
    assert listing.status_code == 200, listing.text
    found = []
    for summary in each(listing.json(), "items"):
        thread, number = str(at(summary, "source")).split("#")
        body = client.get(f"/api/knowledge-data/extractions/{thread}/{number}", headers=headers)
        assert body.status_code == 200, body.text
        found.append(body.json())
    return found


def _base(world: ApiWorld) -> str:
    """The IRI base the server issues IRIs under, read from the project's IRI."""
    described = world.client.get(f"/id/projects/{world.project_id}", headers=world.headers)
    assert described.status_code == 200, described.text
    return str(described.json()["iri"]).removesuffix(f"/projects/{world.project_id}")


def _propose(world: ApiWorld, title: str, edits: JsonValue) -> tuple[str, str]:
    proposed = world.client.post(
        f"/api/projects/{world.project_id}/content/change-sets",
        headers=world.headers,
        json={"title": title, "edits": edits},
    )
    assert proposed.status_code == 201, proposed.text
    body = proposed.json()
    return str(body["change_set"]["change_set_id"]), str(body["head"])


def _approve(world: ApiWorld, curator: dict[str, str], change_set: str, head: str) -> None:
    approved = world.client.post(
        f"/api/content/change-sets/{change_set}/decisions",
        headers=curator,
        json={"kind": "approve", "reviewed_head": head, "comment": "Reviewed."},
    )
    assert approved.status_code == 200, approved.text


def _merge(world: ApiWorld, change_set: str, head: str, *, expected_status: int) -> JsonValue:
    """Ada merges the head; the merge service's answer, which must have `expected_status`."""
    merged = world.client.post(
        f"/api/content/change-sets/{change_set}/merge",
        headers=world.headers,
        json={"reviewed_head": head, "reason": "Reviewed."},
    )
    assert merged.status_code == expected_status, merged.text
    body: JsonValue = merged.json()
    return body
