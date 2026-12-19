"""The library's authoring Workflows run end to end in a project that pins the library
(`library_project.py`; Johannes, 2 Nov 2026: "Ok but only if the processes that are up now
already proofed to work"). Each test starts one library Workflow, runs every step with the fake
connector over the real API, answers as the person where a step asks one, and checks each
step's output against its definition: what an agent step proposes is a change set of the item
kinds it allows, the checks report on it, and the curator's merge in the review step merges it.
Fictional data only."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.checks import CheckStatus
from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import finish_tool, merge_reviewed, upload_output
from tests.api.test_process_contract_routes import _human_step, _workflow
from tests.e2e.acceptance_demo import (
    answer,
    as_object,
    completed,
    go_live,
    item_made,
    merge_in_review,
    person_request,
    proposed_change_set,
    requested,
    step_outputs,
)
from tests.e2e.acceptance_script import check_report
from tests.e2e.authoring_runs import describe_propose_merge, proposing
from tests.e2e.library_project import (
    RELEASE_VERSION,
    current_connector,
    declared_outputs,
    pin_upstream_modules,
    pinned_project,
    rdf_triples,
    recorded_kinds,
    upstream_pin,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.source_control.git_harness import GitUpstream
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration

SHAPES: Final = "01a15989-1bda-77a6-93be-234f644fb1e9"
IMPROVE: Final = "01a15806-d722-75c5-a78e-28bea5f6905b"
EDIT: Final = "01a17d13-e68d-74dd-9105-66113a0dc4c8"
IMPORT: Final = "01a15b43-5293-75c7-aaba-5d84084f72a8"
RELEASE: Final = "01a1838a-3aba-7b53-92a2-410ec1cd53f6"
TAKE_OVER: Final = "01a28e1e-cdbd-7a8c-b152-850072566b51"
CHECK: Final = "019a0000-0000-7000-8000-000000000211"
"""The project's own person step, which gets a new version."""
CHECKING: Final = "019a0000-0000-7000-8000-000000000212"
"""The project's own Workflow that runs that step."""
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
        run = describe_propose_merge(
            project,
            connector,
            SHAPES,
            request,
            step_key="draft",
            agent=proposing([_create(shapes)], request[:60]),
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
        run = describe_propose_merge(
            project,
            connector,
            IMPROVE,
            request,
            step_key="propose",
            agent=proposing([edit], request[:60]),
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
    for kind in ("StepDefinition", "CuratedFile", "Skill", "Tool", "Workflow", "LabelList"):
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
    """The module's page offers the import, since the pins follow its file (19 Dec). The person
    names the branch on the start form: the Run reads it straight from the repository. Only
    the module whose file changed is replaced; the pins name the new commit for both modules,
    in one change set the import proposed itself (E3)."""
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
            upstream_pin(UPSTREAM, remote, first, "src/upstream.ttl", older),
            upstream_pin(OTHER, remote, first, "src/other.ttl", _CELL),
        ],
    }
    pin_upstream_modules(project, PINS, pinned, {UPSTREAM: older, OTHER: _CELL})
    unchanged = demo.reference(OTHER)
    offered = demo.get(f"/projects/{demo.project_id}/content/items/by-id/{UPSTREAM}/take-over")
    assert str(at(offered, "upstream")).rstrip("/").endswith("/upstream"), (
        "its page offers the import"
    )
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


def test_take_over_new_versions_moves_the_workflow_onto_the_steps_new_version(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """His 19 Dec 12:20 word, "runs also started on the items we want to take over": the
    project's step has a new version while its Workflow still runs the older one. The step's
    page offers the take-over, the Run proposes the Workflow on the new version, checks it, and
    the curator's merge in the review step merges it."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    merge_reviewed(
        library_world, "A check", [{**_human_step("Check our draft", ["text"]), "item_id": CHECK}]
    )
    older = demo.reference(CHECK)
    workflow: JsonValue = {
        "operation": "create",
        "item_id": CHECKING,
        "content": _workflow(older, "Checks a draft."),
    }
    merge_reviewed(library_world, "A Workflow that runs the check", [workflow])
    running_older = demo.reference(CHECKING)
    clearer = {
        **_human_step("Check the library draft", ["text"]),
        "operation": "replace",
        "item_id": CHECK,
    }
    merge_reviewed(library_world, "A clearer check", [clearer])
    newer = demo.reference(CHECK)
    page = f"/projects/{demo.project_id}/content/items/by-id/{CHECK}/take-over"
    (offered,) = each(demo.get(page), "moves")
    assert at(offered, "moved_from") == running_older

    with current_connector(library_world):
        thread = project.start(TAKE_OVER, "Take over the clearer check", item=newer)
        go_live(demo, thread)
        report_value = check_report(demo, thread)
        proposed = proposed_change_set(demo, thread)
        merge_in_review(demo, thread, proposed, "The Workflow runs the clearer check.")
        done = completed(demo, thread)

    view = demo.get(f"/content/change-sets/{proposed}")
    assert at(view, "change_set", "state") == "merged"
    assert {str(at(item, "item_id")) for item in each(view, "items")} == {CHECKING}
    moved = at(demo.get(f"/content/items/{demo.reference(CHECKING)}"), "definition")
    assert [at(step, "step") for step in each(moved, "steps")] == [newer]
    assert each(demo.get(page), "moves") == [], "nothing is left to take over"
    assert at(report_value, "change_set_id") == proposed, "the checks ran on the proposal"
    taken = step_outputs(demo, thread, "take_over")
    assert recorded_kinds(taken) == declared_outputs(TAKE_OVER, "take_over")
    assert at(done, "workflow") == project.library_reference(TAKE_OVER)


def _create(content: JsonValue) -> JsonValue:
    return {"operation": "create", "content": content}


RUNS: Final = {
    SHAPES: test_draft_shapes_merges_the_drafted_shapes,
    IMPROVE: test_improve_this_process_merges_the_described_label_list_change,
    EDIT: test_edit_an_item_merges_the_persons_edit,
    IMPORT: test_import_pinned_ontology_modules_proposes_the_changed_module_and_the_moved_pins,
    RELEASE: test_release_an_ontology_module_publishes_the_confirmed_page_as_a_dry_run,
    TAKE_OVER: test_take_over_new_versions_moves_the_workflow_onto_the_steps_new_version,
}
"""Each library Workflow the tests here run, with the test that runs it."""
