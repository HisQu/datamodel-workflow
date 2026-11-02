"""The library's knowledge-data Workflows run end to end in a project that pins the library
(`library_project.py`; Johannes, 2 Nov 2026: "Ok but only if the processes that are up now
already proofed to work"): extraction of instance data, the acceptance of a result, its
correction and the release. Each test runs every step with the fake connector over the real
API, answers as the curator where a step asks one, and checks each step's output against its
definition. A result no Workflow of its own reviews comes from the project's own one-step
extraction (the world's Thread): opening its review starts the library's acceptance, as the
web app does. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import ValueKind
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from tests.api.library_extraction import extractions
from tests.api.routes.data.test_instance_data_routes import PREFIX_LINES, _statement
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    as_object,
    attach,
    call,
    completed,
    finish_agent,
    input_text,
    last_result,
    payload_of,
    person_request,
    requested,
    run_step,
    step_outputs,
    waiting_step,
)
from tests.e2e.library_project import (
    current_connector,
    declared_outputs,
    pinned_project,
    recorded_kinds,
    run_shipped_tool,
)
from tests.support import at, each, workflow_of

if TYPE_CHECKING:
    from pathlib import Path

    from httpx2 import Response
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo
    from tests.e2e.library_project import PinnedProject

pytestmark = pytest.mark.mongo_integration

EXTRACTION: Final = "01a15e6f-3a8e-702a-97f7-3ac811a95a50"
ACCEPT: Final = "01a1813d-96f0-7556-9642-44e6c320707a"
CORRECT: Final = "01a15ec0-9928-7280-ba3b-cedf2aabee48"
RELEASE: Final = "01a17c97-5fc0-75e7-8343-9a4e5785ee6b"
ORTWIN: Final = 'entity:ortwin a ex:Person ; ex:name "Ortwin Fabelmann" .'
CORRECTED_NAME: Final = "Ortwin Fabelmann der Ältere"
METADATA: Final[dict[str, JsonValue]] = {
    "title": "Fictional register, first release",
    "licence": "CC-BY-4.0",
    "description": "Invented clerics.",
    "keywords": ["fictional"],
}


def test_extraction_extracts_reviews_and_accepts_instance_data(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(EXTRACTION, "Extract Ortwin's entry")
        expand = attach(demo, thread, connector)
        assert at(expand, "step_key") == "prepare_subject.expand"
        written = run_shipped_tool(
            connector, expand, "expand-abbreviations.mjs", tmp_path, held=True
        )
        extract = demo.next_start(connector)
        assert at(extract, "step_key") == "extract"
        _submit(demo, connector, extract, [_statement(ORTWIN, "head", "Ortwin Fabelmann")])
        extracted = last_result(demo, thread)
        review = answer(demo, thread, "review_extraction", result=extracted, comment="Exact.")
        decision = answer(demo, thread, "accept", choice="accept", comment="Says what he is.")
        done = completed(demo, thread)

    assert "Fabelmann, clericus" in str(at(written["expanded"], 0, "text")), "written out"
    given = input_text(requested(demo, thread, "turn_requested", "extract"))
    assert "Fabelmann, clericus" in given, "extract reads the written-out entry"
    assert at(extracted, "output_kind") == ValueKind.INSTANCE_DATA, "its specified output"
    recorded = demo.get(f"/knowledge-data/extractions/{thread}/{review}")
    assert at(recorded, "state") == "accepted", "decided in the Run's own acceptance step"
    assert at(recorded, "facts", "generation", "kind") == "human_review"
    reviewed = payload_of(demo, thread, review)["result"]
    asked = payload_of(demo, thread, payload_of(demo, thread, decision)["answers_entry"])
    assert [at(shown, "value") for shown in each(asked, "inputs")] == [reviewed]
    assert at(done, "workflow") == project.library_reference(EXTRACTION)


def test_accept_the_knowledge_data_decides_a_result_no_review_decided(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        source = _own_extraction(library_world, connector, project)
    run = _accepted(project, source)

    accepting = workflow_of(demo.get(f"/threads/{run}"))
    assert accepting == project.library_reference(ACCEPT), "the library's acceptance"
    (record,) = (record for record in extractions(library_world) if at(record, "source") == source)
    assert at(record, "state") == "accepted"


def test_correct_knowledge_data_corrects_a_result_and_keeps_its_individuals(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """A Thread forked at the result, onto "Correct knowledge data", reviews exactly that
    result (`@fork_point`); the corrected result is accepted in the same Run."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        source = _own_extraction(library_world, connector, project)
    (base,) = (record for record in extractions(library_world) if at(record, "source") == source)
    base_thread = source.split("#")[0]
    bindings = as_object(at(demo.get(f"/threads/{base_thread}"), "facts", "bindings"))
    forked = demo.post(
        f"/threads/{base_thread}/fork",
        {
            "at_entry": int(str(at(base, "facts", "generation", "result_entry"))),
            "title": "Correct knowledge data",
            "bindings": {**bindings, "content_version": demo.latest()},
            "workflow": project.library_reference(CORRECT),
            "continue_with_step": "correct",
            "client_request_id": f"correct-{base_thread}",
        },
    )
    fork = str(forked["thread_id"])
    if at(demo.get(f"/threads/{fork}"), "facts", "projection", "open_human_step") is None:
        run_step(demo, fork, "correct")  # a fork starts no step by itself (T-10)
    asked = person_request(demo, fork, "correct")
    (shown,) = (as_object(at(given, "value")) for given in each(asked, "inputs"))
    original = [
        str(triple)
        for statement in each(shown, "statements")
        for triple in each(statement, "triples")
    ]
    assert any("Ortwin Fabelmann" in triple for triple in original), "exactly the forked result"
    corrected = {
        **shown,
        "statements": [_renamed(statement) for statement in each(shown, "statements")],
    }
    correction = answer(demo, fork, "correct", result=corrected, comment="His full name.")
    answer(demo, fork, "accept", choice="accept", comment="The full name is right.")
    done = completed(demo, fork)

    record = demo.get(f"/knowledge-data/extractions/{fork}/{correction}")
    assert at(record, "state") == "accepted"
    facts = str(at(record, "facts"))
    assert CORRECTED_NAME in facts, "the corrected statement"
    individuals = {triple.split(" ")[0] for triple in original}
    assert all(individual in facts for individual in individuals), "the individuals keep their IRIs"
    assert at(done, "workflow") == project.library_reference(CORRECT)


def test_release_the_knowledge_data_releases_the_confirmed_request(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """This installation has no ResearchSpace, like the shipped defaults (`[data.researchspace]
    export_target = ""`): `where` refuses publishing there, before anything is released (O1 of
    the library proof, 2 Nov), so the person releases in DMW only, and the publish step runs and
    exports nothing."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        source = _own_extraction(library_world, connector, project)
    _accepted(project, source)
    thread = project.start(RELEASE, "Release the register")
    what: dict[str, JsonValue] = {
        "model_version": demo.latest().split("@")[1],
        "members": [source],
        "expected_latest_version": 0,
    }
    described = {**what, "metadata": METADATA}
    for step_key, value in (("what", what), ("metadata", described)):
        answer(demo, thread, step_key, result=_request(value))
    to_researchspace = {**described, "publish_to_researchspace": True}
    refused = _refused(demo, thread, "where", result=_request(to_researchspace))
    assert (refused.status_code, refused.json()["code"]) == (409, "researchspace_not_configured")
    chosen = {**described, "publish_to_researchspace": False}
    answer(demo, thread, "where", result=_request(chosen))
    answer(demo, thread, "review", result=_request(chosen), comment="Ready to release.")
    done = completed(demo, thread)

    released = step_outputs(demo, thread, "release")
    assert recorded_kinds(released) == declared_outputs(RELEASE, "release")
    (release,) = released.values()
    assert (at(release, "value", "version"), at(release, "value", "title")) == (
        1,
        METADATA["title"],
    )
    published = step_outputs(demo, thread, "publish")
    assert recorded_kinds(published) == declared_outputs(RELEASE, "publish")
    dataset = demo.get(f"/datasets/{at(release, 'value', 'dataset_id')}/versions/1")
    assert source in str(dataset), "the accepted result is its member"
    assert at(done, "workflow") == project.library_reference(RELEASE)


def _own_extraction(
    world: ApiWorld, connector: WebSocketTestSession, project: PinnedProject
) -> str:
    """The project's own one-step extraction (the world's Thread) records Ortwin's statement,
    which no review step of its Workflow reviews; the result's key."""
    start = attach(project.demo, world.thread_id, connector)
    _submit(project.demo, connector, start, [_statement(ORTWIN, "head", "Ortwin Fabelmann")])
    (record,) = extractions(world)
    return str(at(record, "source"))


def _accepted(project: PinnedProject, source: str) -> str:
    """A curator opens the result's review, which starts the project's "Accept the knowledge
    data", and accepts it there; the acceptance Run."""
    demo = project.demo
    thread, entry = source.split("#")
    opened = demo.post(f"/knowledge-data/extractions/{thread}/{entry}/review", None, status=200)
    run, step_key = str(opened["thread_id"]), str(opened["step_key"])
    assert step_key == "accept"
    answer(demo, run, step_key, choice="accept", comment="Says what he is.")
    done = completed(demo, run)
    assert at(done, "workflow") == project.library_reference(ACCEPT)
    return run


def _submit(
    demo: Demo,
    connector: WebSocketTestSession,
    start: dict[str, JsonValue],
    statements: list[JsonValue],
) -> None:
    """The extracting agent submits `statements` as instance data and finishes."""
    accept_turn(connector, start)
    call(demo, start, "submit_instance_data", {"prefixes": PREFIX_LINES, "statements": statements})
    finish_agent(connector, start, "Submitted the statements.")


def _refused(demo: Demo, thread_id: str, step_key: str, **response: JsonValue) -> Response:
    """A participant's answer to the person step `step_key`, which waits, that the server
    refuses: the step still waits for its answer afterwards."""
    step = waiting_step(demo, thread_id)
    assert at(step, "step_key") == step_key, step
    sent = demo.world.client.post(
        f"/api/threads/{thread_id}/human-inputs",
        json={
            "answers_entry": step["request_entry"],
            **response,
            "client_request_id": f"{step_key}-{thread_id}-refused",
        },
        headers=demo.world.headers,
    )
    assert at(waiting_step(demo, thread_id), "request_entry") == step["request_entry"]
    return sent


def _request(value: JsonValue) -> JsonValue:
    """A release request as a person's answer gives it."""
    return {
        "output_kind": "value",
        "value_kind": "release_request",
        "value": value,
        "digest": jcs_digest(value),
    }


def _renamed(statement: object) -> JsonValue:
    """The statement with Ortwin's corrected name."""
    triples: list[JsonValue] = [
        str(triple).replace('"Ortwin Fabelmann"', f'"{CORRECTED_NAME}"')
        for triple in each(statement, "triples")
    ]
    return {**as_object(statement), "triples": triples}


RUNS: Final = {
    EXTRACTION: test_extraction_extracts_reviews_and_accepts_instance_data,
    ACCEPT: test_accept_the_knowledge_data_decides_a_result_no_review_decided,
    CORRECT: test_correct_knowledge_data_corrects_a_result_and_keeps_its_individuals,
    RELEASE: test_release_the_knowledge_data_releases_the_confirmed_request,
}
"""Each library Workflow the tests here run, with the test that runs it."""
