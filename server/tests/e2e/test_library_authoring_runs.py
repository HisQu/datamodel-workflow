"""The library's authoring Workflows run end to end in a project that pins the library
(`library_project.py`; Johannes, 2 Nov 2026: "Ok but only if the processes that are up now
already proofed to work"). Each test starts one library Workflow, runs every step with the fake
connector over the real API, answers as the person where a step asks one, and checks each
step's output against its definition: what an agent step proposes is a change set of the item
kinds it allows, the checks report on it, and the curator's merge in the review step merges it.
Fictional data only."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.steps import AgentStepDefinition, ChangeSetOutput
from dmw.kernel.checks import CheckStatus
from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import finish_tool, merge_reviewed, upload_output
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    as_object,
    call,
    completed,
    finish_agent,
    go_live,
    input_text,
    item_made,
    merge_in_review,
    person_request,
    proposed_change_set,
    requested,
    step_outputs,
)
from tests.e2e.acceptance_script import check_report
from tests.e2e.library_project import (
    RELEASE_VERSION,
    current_connector,
    declared_outputs,
    pinned_project,
    rdf_triples,
    recorded_kinds,
    step_definition,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.source_control.git_harness import GitUpstream
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.library_project import PinnedProject

pytestmark = pytest.mark.mongo_integration

SHAPES: Final = "01a15989-1bda-77a6-93be-234f644fb1e9"
IMPROVE: Final = "01a15806-d722-75c5-a78e-28bea5f6905b"
EDIT: Final = "01a17d13-e68d-74dd-9105-66113a0dc4c8"
IMPORT: Final = "01a15b43-5293-75c7-aaba-5d84084f72a8"
RELEASE: Final = "01a1838a-3aba-7b53-92a2-410ec1cd53f6"
EX: Final = FICTIONAL_NAMESPACE
UPSTREAM: Final = "019a0000-0000-7000-8000-000000000201"
"""The upstream module whose file changes."""
OTHER: Final = "019a0000-0000-7000-8000-000000000203"
"""The upstream module whose file stays the same."""
PINS: Final = "019a0000-0000-7000-8000-000000000202"
"""The pins artifact, bound to `upstream_modules`."""
_ABBOT: Final = (
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
    '<http://example.invalid/upstream#Abbot> a owl:Class ; rdfs:label "Abbot"@en .\n'
)
_CELL: Final = (
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "<http://example.invalid/upstream#Cell> a owl:Class .\n"
)


def test_draft_shapes_merges_the_drafted_shapes(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    turtle = (
        f"@prefix ex: <{EX}> .\n@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
        "ex:NamedOnceShape a sh:NodeShape ; sh:targetClass ex:Person ;\n"
        "    sh:property ex:OneNameShape .\n"
        'ex:OneNameShape sh:path ex:name ; sh:maxCount 1 ; sh:message "One name." .\n'
    )
    shapes: JsonValue = {
        "kind": "shapes",
        "name": "Persons have one name",
        "turtle": turtle,
        "inference": "none",
    }
    request = "Each person should have one name only."
    with current_connector(library_world) as connector:
        run = _describe_propose_merge(
            project, connector, SHAPES, request, step_key="draft", edit=_create(shapes)
        )

    (item,) = run.items
    stored = str(at(item_made(project.demo, item), "rdf", "turtle"))
    assert rdf_triples(stored) == rdf_triples(turtle), "the drafted shapes, as canonical Turtle"


def test_improve_this_process_merges_the_described_label_list_change(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """The assistant changes the project's own process item, its label list."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    labels = as_object(
        at(project.demo.get(f"/content/items/{project.own('label_list')}"), "definition")
    )
    office: JsonValue = {
        "key": "office",
        "name": "Office",
        "description": "An office a cleric holds.",
        "guidelines": "Mark the office's name.",
        "examples": ["cleric"],
        "ontology_terms": [],
    }
    existing = labels["labels"]
    assert isinstance(existing, list)
    changed: JsonValue = {**labels, "labels": [*existing, office]}
    request = "The annotators should also mark offices, such as cleric."
    edit: JsonValue = {
        "operation": "replace",
        "item_id": project.roles["label_list"],
        "content": changed,
    }
    with current_connector(library_world) as connector:
        run = _describe_propose_merge(
            project, connector, IMPROVE, request, step_key="propose", edit=edit
        )

    (item,) = run.items
    keys = [
        at(label, "key") for label in each(item_made(project.demo, item), "definition", "labels")
    ]
    assert keys == ["person", "place", "office"]
    assert project.own("label_list") == at(item, "new"), "the next Run reads the new label list"


def test_ask_the_agent_finds_improve_this_process_for_the_kinds_it_proposes(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """Spec: F37, ADR-0031 D3 and authoring-ui AU-2: "Ask the agent" starts the project's
    "Improve this process", found by its purpose `change_process`, wherever its proposal step
    can propose the item's kind. The web asks the server which Workflows give that kind; the
    answer reads the Workflow's exports, so the proposal's change set must be one of them, or
    the agent is never offered (Sol R1 S1)."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    improve = project.library_reference(IMPROVE)
    listed = demo.get(f"/projects/{demo.project_id}/content/workflows")
    assert [
        at(entry, "purpose")
        for entry in each(listed, "workflows")
        if at(entry, "reference") == improve
    ] == ["change_process"]
    for kind in ("StepDefinition", "Artifact", "Skill", "Tool", "Workflow", "LabelList"):
        prepared = demo.post(
            f"/projects/{demo.project_id}/content/prepare",
            {
                "version": None,
                "wanted_output": {"type": f"https://w3id.org/hisqu/dmw/process#{kind}"},
            },
            status=200,
        )
        offered = [at(entry, "reference") for entry in each(prepared, "workflows")]
        assert improve in offered, kind


def test_edit_an_item_merges_the_persons_edit(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    edited = project.own("corpus_description")
    text = "An invented register of clerics, one entry per petition."
    content: JsonValue = {
        **as_object(at(demo.get(f"/content/items/{edited}"), "definition")),
        "text": text,
    }
    thread = project.start(EDIT, "Edit the corpus description", item=edited)
    asked = person_request(demo, thread, "edit")
    assert [at(given, "text") for given in each(asked, "inputs")] == [edited], "the exact version"
    saved = demo.post(
        f"/projects/{demo.project_id}/content/change-sets",
        {
            "title": "Describe the register's entries",
            "edits": [
                {
                    "operation": "replace",
                    "item_id": project.roles["corpus_description"],
                    "content": content,
                }
            ],
        },
    )
    change_set = str(at(saved, "change_set", "change_set_id"))
    result: JsonValue = {
        "output_kind": "change_set",
        "change_set_id": change_set,
        "head": str(saved["head"]),
    }
    answer(demo, thread, "edit", result=result)
    merge_in_review(demo, thread, change_set, "The description is right.")
    done = completed(demo, thread)

    view = demo.get(f"/content/change-sets/{change_set}")
    assert at(view, "change_set", "state") == "merged"
    assert (
        at(demo.get(f"/content/items/{project.own('corpus_description')}"), "definition", "text")
        == text
    )
    assert recorded_kinds(step_outputs(demo, thread, "merge")) == declared_outputs(EDIT, "merge")
    assert at(done, "workflow") == project.library_reference(EDIT)


def test_import_pinned_ontology_modules_proposes_the_changed_module_and_the_moved_pins(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """The person names the branch on the start form: the Run reads it straight from the
    repository. Only the module whose file changed is replaced; the pins name the new commit
    for both modules, in one change set the import proposed itself (E3)."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    repository = GitUpstream(tmp_path / "upstream")
    older = _ABBOT
    newer = f"{_ABBOT}<http://example.invalid/upstream#Prior> a owl:Class .\n"
    files = {"src/upstream.ttl": older.encode(), "src/other.ttl": _CELL.encode()}
    first = str(repository.commit("main", files))
    second = repository.commit("main", {"src/upstream.ttl": newer.encode()})
    remote = Path(repository.remote).as_uri()
    pinned: JsonValue = {
        "description": "The upstream team's modules.",
        "modules": [
            _pin(UPSTREAM, remote, first, "src/upstream.ttl", older),
            _pin(OTHER, remote, first, "src/other.ttl", _CELL),
        ],
    }
    _pin_modules(project, pinned, {UPSTREAM: older, OTHER: _CELL})
    unchanged = demo.reference(OTHER)
    with current_connector(library_world):
        thread = project.start(IMPORT, "Import the upstream modules", version="main")
        go_live(demo, thread)
        report_value = check_report(demo, thread)
        proposed = proposed_change_set(demo, thread)
        merge_in_review(demo, thread, proposed, "The files are the upstream team's, unchanged.")
        done = completed(demo, thread)

    imported = step_outputs(demo, thread, "import")
    assert recorded_kinds(imported) == declared_outputs(IMPORT, "import")
    view = demo.get(f"/content/change-sets/{proposed}")
    assert at(view, "change_set", "state") == "merged"
    assert {str(at(item, "item_id")) for item in each(view, "items")} == {UPSTREAM, PINS}
    stored = str(at(demo.get(f"/content/items/{demo.reference(UPSTREAM)}"), "rdf", "turtle"))
    assert rdf_triples(stored) == rdf_triples(newer), "the new file's triples, unchanged"
    assert demo.reference(OTHER) == unchanged, "a module whose file is the same stays"
    pins_item = demo.get(f"/content/items/{demo.reference(PINS)}")
    saved = as_object(at(pins_item, "definition", "content"))
    moved, kept = (as_object(pin) for pin in each(saved, "modules"))
    assert {at(pin, "commit") for pin in (moved, kept)} == {str(second)}
    assert at(moved, "sha256") == hashlib.sha256(newer.encode()).hexdigest()
    assert at(moved, "item_sha256") == hashlib.sha256(stored.encode()).hexdigest()
    assert at(kept, "sha256") == hashlib.sha256(_CELL.encode()).hexdigest()
    assert (at(report_value, "change_set_id"), at(report_value, "status")) == (
        proposed,
        CheckStatus.PASSED,
    )
    assert at(done, "workflow") == project.library_reference(IMPORT)


def test_release_an_ontology_module_publishes_the_confirmed_page_as_a_dry_run(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    page = b"<!DOCTYPE html><html><body><h1>Fictional register ontology</h1></body></html>"
    with current_connector(library_world) as connector:
        thread = project.start(RELEASE, "Release the register ontology")
        go_live(demo, thread)
        report = check_report(demo, thread)
        documentation = demo.next_start(connector)
        assert at(documentation, "step_key") == "documentation"
        uploaded = upload_output(library_world, documentation, "page", page)
        rendered: JsonValue = {"title": "Fictional register ontology", "page": uploaded}
        finish_tool(connector, documentation, {"page": rendered})
        shown = step_outputs(demo, thread, "documentation")["page"]
        answer(demo, thread, "review", result=shown, comment="The page shows the release.")
        done = completed(demo, thread)

    assert at(report, "status") == CheckStatus.PASSED, "the bound model version's checks"
    read = requested(demo, thread, "tool_turn_requested", "documentation")
    assert [at(use, "references_read") for use in each(read, "versions_used", "inputs")] == [
        [project.own("released_module")]
    ]
    assert recorded_kinds(step_outputs(demo, thread, "documentation")) == declared_outputs(
        RELEASE, "documentation"
    )
    published = step_outputs(demo, thread, "publish")
    assert recorded_kinds(published) == declared_outputs(RELEASE, "publish")
    (publication,) = published.values()
    named = compact_json_text(at(publication, "value"))
    assert f"/{RELEASE_VERSION}" in named, "its files are named by the module's version"
    assert at(done, "workflow") == project.library_reference(RELEASE)


def _create(content: JsonValue) -> JsonValue:
    return {"operation": "create", "content": content}


@dataclass(frozen=True, slots=True)
class _Proposed:
    """A describe-propose-check-review-merge Run's check report and merged items."""

    report: dict[str, JsonValue]
    items: list[dict[str, JsonValue]]


def _describe_propose_merge(
    project: PinnedProject,
    connector: WebSocketTestSession,
    workflow: str,
    request: str,
    *,
    step_key: str,
    edit: JsonValue,
) -> _Proposed:
    """A person describes the request, the agent step `step_key` proposes one item edit, the
    checks run, and the curator merges it in the review step.
    Checked against the step's definition: its input carries the request, it outputs the
    change set, whose items are of the kinds it allows, the checks report on that change set
    and pass, and the merge merges it."""
    demo = project.demo
    thread = project.start(workflow, request[:60])
    go_live(demo, thread)
    answer(demo, thread, "describe", comment=request)
    start = demo.next_start(connector)
    assert at(start, "step_key") == step_key
    accept_turn(connector, start)
    edits: list[JsonValue] = [edit]
    proposed = call(demo, start, "propose_change_set", {"title": request[:60], "edits": edits})
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, start, "Proposed the change.")
    report = check_report(demo, thread)
    change_set = str(proposed["change_set_id"])
    merge_in_review(demo, thread, change_set, "It does what was asked.")
    done = completed(demo, thread)

    assert request in input_text(requested(demo, thread, "turn_requested", step_key))
    assert at(step_outputs(demo, thread, step_key)["result"], "change_set_id") == change_set
    view = demo.get(f"/content/change-sets/{change_set}")
    assert at(view, "change_set", "state") == "merged"
    items = [as_object(item) for item in each(view, "items")]
    definition = step_definition(workflow, step_key).definition
    assert isinstance(definition, AgentStepDefinition)
    assert isinstance(definition.output, ChangeSetOutput)
    allowed = {kind.value for kind in definition.output.allowed_item_kinds}
    assert {str(at(item, "kind")) for item in items} <= allowed
    assert (at(report, "change_set_id"), at(report, "status")) == (change_set, CheckStatus.PASSED)
    assert recorded_kinds(step_outputs(demo, thread, "merge")) == declared_outputs(
        workflow, "merge"
    )
    assert at(done, "workflow") == project.library_reference(workflow)
    return _Proposed(report, items)


def _pin(item_id: str, remote: str, commit: str, path: str, turtle: str) -> JsonValue:
    return {
        "module": item_id,
        "repository": remote,
        "commit": commit,
        "path": path,
        "sha256": hashlib.sha256(turtle.encode()).hexdigest(),
        "licence": "CC BY 4.0",
        "ref": "main",
    }


def _pin_modules(project: PinnedProject, pins: JsonValue, modules: dict[str, str]) -> None:
    """A curator adds the upstream files as modules with their pins, binds the pins to
    `upstream_modules`, then records each stored item's hash in its pin, as a first import
    leaves them."""
    demo = project.demo
    (reference,) = (
        str(at(item, "reference"))
        for item in each(demo.get(f"/projects/{demo.project_id}/content/items"), "items")
        if at(item, "name") == "Fictional bindings"
    )
    bindings = as_object(at(demo.get(f"/content/items/{reference}"), "definition"))
    roles = {**as_object(at(bindings, "content", "roles")), "upstream_modules": PINS}
    edits: list[JsonValue] = [
        {
            "operation": "create",
            "item_id": item_id,
            "content": {"kind": "ontology_module", "name": "Upstream", "turtle": turtle},
        }
        for item_id, turtle in modules.items()
    ]
    pins_item: JsonValue = {
        "kind": "artifact",
        "name": "Upstream ontology modules",
        "description": "The upstream team's modules, pinned.",
        "derived_from": [],
        "media_type": "application/json",
        "schema": "dmw-upstream-modules/1",
        "content": pins,
    }
    edits += [
        {"operation": "create", "item_id": PINS, "content": pins_item},
        {
            "operation": "replace",
            "item_id": reference.split("@", 1)[0],
            "content": {**bindings, "content": {**as_object(bindings["content"]), "roles": roles}},
        },
    ]
    merge_reviewed(demo.world, "Pin the upstream modules", edits)

    def item_sha256(item_id: str) -> str:
        stored = at(demo.get(f"/content/items/{demo.reference(item_id)}"), "rdf", "turtle")
        return hashlib.sha256(str(stored).encode()).hexdigest()

    hashed: list[JsonValue] = [
        {**as_object(pin), "item_sha256": item_sha256(str(at(pin, "module")))}
        for pin in each(pins, "modules")
    ]
    hashed_pins: JsonValue = {
        **as_object(pins_item),
        "content": {**as_object(pins), "modules": hashed},
    }
    recorded: JsonValue = {
        "operation": "replace",
        "item_id": PINS,
        "content": hashed_pins,
        "based_on": demo.reference(PINS).split("@", 1)[1],
    }
    merge_reviewed(demo.world, "Record the imported items' hashes", [recorded])


RUNS: Final = {
    SHAPES: test_draft_shapes_merges_the_drafted_shapes,
    IMPROVE: test_improve_this_process_merges_the_described_label_list_change,
    EDIT: test_edit_an_item_merges_the_persons_edit,
    IMPORT: test_import_pinned_ontology_modules_proposes_the_changed_module_and_the_moved_pins,
    RELEASE: test_release_an_ontology_module_publishes_the_confirmed_page_as_a_dry_run,
}
"""Each library Workflow the tests here run, with the test that runs it."""
