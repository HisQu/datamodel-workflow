"""The agent builds a process schema in the library's "Improve this process" (the orchestrator's
brief agent-builds-schema, 14 Dec 2026): it looks at what exists first, builds a schema that
starts from a document and runs to its end, derives a library schema that fits rather than
writing a new one, and retires in the same change set what the change replaces, while a Run
already on the retired schema finishes. The agent is scripted over the real API with the fake
connector, so this proves what the server lets an agent step read and do, not what an LLM
chooses. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from tests.api.routes.threads.test_threads_routes import _rpc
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
    requested,
    run_step,
    start_run,
)
from tests.e2e.acceptance_script import mark
from tests.e2e.authoring_runs import describe_propose_merge, proposing
from tests.e2e.library_project import current_connector, pinned_project
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo
    from tests.e2e.library_project import PinnedProject

pytestmark = pytest.mark.mongo_integration

IMPROVE: Final = "01a15806-d722-75c5-a78e-28bea5f6905b"
"""The library's "Improve this process"."""
ANNOTATE_STEP: Final = "01a15806-d722-75c5-a78e-28aec30ac3ed"
"""The library step that marks passages of the Run's subject, the entry it works on."""
ANNOTATE_WORKFLOW: Final = "01a1a0df-4f92-7311-89c3-39c8e93fc9df"
"""The library's "Annotate the entry"."""
OLD: Final = "019a0000-0000-7000-8000-0000000003a1"
"""The project's own schema the new one replaces."""
NEW: Final = "019a0000-0000-7000-8000-0000000003a2"
MARKS: Final = (("head", "Ortwin Fabelmann", "person"),)


def _marking_schema(project: PinnedProject, name: str) -> JsonValue:
    """A schema of the library's annotation step, which reads the Run's subject."""
    return {
        "kind": "workflow",
        "name": name,
        "description": "Marks the persons in one entry of the register.",
        "structure": {"kind": "sequence"},
        "exports": {},
        "derived_from": None,
        "steps": [
            {
                "key": "annotate",
                "step": project.library_reference(ANNOTATE_STEP),
                "role": "main",
                "start": "on_request",
                "input_bindings": {},
            }
        ],
    }


def _found(demo: Demo, start: dict[str, JsonValue], query: str, kind: str) -> set[str]:
    """The item IDs `find_process_items` gives the turn's agent for `query`."""
    hits = call(demo, start, "find_process_items", {"query": query, "kinds": [kind]})
    return {str(at(hit, "item_id")) for hit in each(hits, "items")}


def _finish(demo: Demo, connector: WebSocketTestSession, thread: str) -> dict[str, JsonValue]:
    """The host asks for the Run's annotation step, its agent marks the person, and the Run
    completes; its completion."""
    run_step(demo, thread, "annotate")
    mark(demo, connector, demo.next_start(connector, thread), "annotate", MARKS)
    done = completed(demo, thread)
    read = input_text(requested(demo, thread, "turn_requested", "annotate"))
    assert "Ortwin Fabelmann" in read, "the step read the Run's subject, the entry"
    return done


def test_a_new_schema_built_on_the_library_starts_from_the_entry_and_runs_to_its_end(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """The proposal step's agent can look first, at the library's steps and at the corpus, and
    the schema it builds from a library step reads the Run's subject and completes."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    request = "I need a process that marks the persons in each entry."
    schema = _marking_schema(project, "Mark the persons")

    def look_then_propose(demo: Demo, start: dict[str, JsonValue]) -> str:
        offered = _rpc(demo.world, demo.token(start), "tools/list")
        tools = {str(at(tool, "name")) for tool in each(offered, "result", "tools")}
        assert {"find_process_items", "search_corpus", "validate_definition"} <= tools
        assert ANNOTATE_STEP in _found(demo, start, "Annotate the entry", "step")
        checked = call(demo, start, "validate_definition", {"content": schema})
        assert checked == {"valid": True, "problems": []}
        edits: list[JsonValue] = [{"operation": "create", "item_id": NEW, "content": schema}]
        proposed = call(demo, start, "propose_change_set", {"title": request, "edits": edits})
        return str(proposed["change_set_id"])

    demo = project.demo
    with current_connector(library_world) as connector:
        describe_propose_merge(
            project, connector, IMPROVE, request, step_key="propose", agent=look_then_propose
        )
        built = demo.reference(NEW)
        thread = start_run(demo, built, "Mark the persons of the entry")
        go_live(demo, thread)
        done = _finish(demo, connector, thread)

    assert at(done, "workflow") == built


def test_an_authoring_run_that_binds_no_corpus_finds_the_entry_by_a_word_and_reads_it(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """The walk of 14 Dec: a new process schema binds no corpus and no subject, and its agent
    could count the project's letter but not read it. Its search reaches the project's
    corpora (threads.md T-3a), and a hit's exact reference reads the entry."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    client = library_world.client
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    assert client.portal is not None
    client.portal.call(resources.content.search_preparation.until_prepared)
    with current_connector(library_world) as connector:
        improve = project.library_reference(IMPROVE)
        thread = start_run(demo, improve, "Mark the persons", on_entry=False)
        go_live(demo, thread)
        answer(demo, thread, "describe", comment="I need a process that marks the persons.")
        start = demo.next_start(connector)
        accept_turn(connector, start)
        found = call(demo, start, "search_corpus", {"query": "Fabelmann"})
        hit = each(found, "hits")[0]
        read = call(demo, start, "read_source_text", {"reference": str(at(hit, "document"))})
        finish_agent(connector, start, "Read the entry.")

    assert demo.corpus_version in each(found, "corpus_versions")
    assert "Ortwin Fabelmann" in str(at(read, "text"))


def test_a_request_a_library_schema_fits_gives_the_projects_derived_copy(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """The agent finds the library schema that fits and derives it: the project's copy names
    the exact library version it varies and is offered in its place."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    request = "Annotate each entry as the library does, under our project's name for it."
    source = project.library_reference(ANNOTATE_WORKFLOW)
    library_schema = as_object(at(project.demo.get(f"/content/items/{source}"), "definition"))
    copy: JsonValue = {**library_schema, "name": "Annotate a register entry"}

    def find_then_derive(demo: Demo, start: dict[str, JsonValue]) -> str:
        assert ANNOTATE_WORKFLOW in _found(demo, start, "Annotate the entry", "workflow")
        edits: list[JsonValue] = [
            {"operation": "derive", "source": source, "content": copy, "within": None}
        ]
        proposed = call(demo, start, "propose_change_set", {"title": request, "edits": edits})
        return str(proposed["change_set_id"])

    with current_connector(library_world) as connector:
        run = describe_propose_merge(
            project, connector, IMPROVE, request, step_key="propose", agent=find_then_derive
        )

    (made,) = run.items
    assert at(made, "kind") == "workflow"
    stored = item_made(project.demo, made)
    assert at(stored, "definition", "derived_from") == [source]
    assert at(stored, "definition", "name") == "Annotate a register entry"
    demo = project.demo
    listed = demo.get(f"/projects/{demo.project_id}/content/workflows")
    offered = {str(at(entry, "reference")).split("@")[0] for entry in each(listed, "workflows")}
    assert str(at(made, "item_id")) in offered
    assert ANNOTATE_WORKFLOW not in offered, "the copy replaces the library schema here (PG-6a)"


def test_the_replaced_schema_is_retired_in_the_change_set_and_its_running_run_finishes(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """Retiring takes two commits of the one change set the replacement comes in, deprecated
    with its replacement named, then retired (PG-6). After the merge the old schema starts no
    new work, while a Run already on it finishes on its pinned version."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    old = _marking_schema(project, "Mark the persons")
    new = {**as_object(old), "name": "Mark the persons and places"}
    replaced = {"replaced_by": NEW, "reason": "Replaced by Mark the persons and places."}
    request = "Replace our marking process with one that marks persons and places."

    def replace_and_retire(demo: Demo, start: dict[str, JsonValue]) -> str:
        first: list[JsonValue] = [
            {"operation": "create", "item_id": NEW, "content": new},
            _lifecycle_edit(old, old_version.split("@")[1], {"state": "deprecated", **replaced}),
        ]
        proposed = call(demo, start, "propose_change_set", {"title": request, "edits": first})
        (deprecated,) = (
            str(at(item, "new_version")).split("@")[1]
            for item in each(proposed, "items")
            if at(item, "item_id") == OLD
        )
        retire = _lifecycle_edit(old, deprecated, {"state": "retired", **replaced})
        again = call(
            demo,
            start,
            "propose_change_set",
            {
                "title": request,
                "change_set_id": proposed["change_set_id"],
                "expected_head": proposed["head"],
                "edits": [retire],
            },
        )
        return str(again["change_set_id"])

    with current_connector(library_world) as connector:
        made: list[JsonValue] = [{"operation": "create", "item_id": OLD, "content": old}]
        describe_propose_merge(
            project,
            connector,
            IMPROVE,
            "I need a process that marks the persons in each entry.",
            step_key="propose",
            agent=proposing(made, "Mark the persons"),
        )
        old_version = demo.reference(OLD)
        running = start_run(demo, old_version, "A Run on the old schema")
        go_live(demo, running)
        describe_propose_merge(
            project, connector, IMPROVE, request, step_key="propose", agent=replace_and_retire
        )
        listed = demo.get(f"/projects/{demo.project_id}/content/workflows")
        done = _finish(demo, connector, running)

    starts = {
        str(at(entry, "reference")).split("@")[0]: at(entry, "starts_new_work")
        for entry in each(listed, "workflows")
    }
    assert (starts[OLD], starts[NEW]) == (False, True), "only the replacement is offered"
    assert at(done, "workflow") == old_version, "the Run finishes on the version it pinned"


def _lifecycle_edit(schema: JsonValue, based_on: str, lifecycle: JsonValue) -> JsonValue:
    """The next version of the old schema, unchanged but for its `lifecycle`."""
    content = {**as_object(schema), "lifecycle": lifecycle}
    return {"operation": "replace", "item_id": OLD, "based_on": based_on, "content": content}
