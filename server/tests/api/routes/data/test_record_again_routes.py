"""A Run output whose recording as knowledge data failed is listed by its problem entry and
recorded again from there (knowledge-data.md K-2, PRV-181). Module C's real handoff writes the
failure and the route reads it back, so the problem's writer and its reader cannot drift apart.
Fictional people, devices and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import SystemGroup
from dmw.api.resources import ApplicationResources
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.knowledge_recording.service import KnowledgeHandoff
from tests.api.routes.data.knowledge_world import annotated, member, ok
from tests.support import at, each, facts_of, workflow_of

if TYPE_CHECKING:
    from dmw.data import ExtractionFacts, RecordedExtraction
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def failed_recording(world: ApiWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    """The step annotates while module D refuses every recording, as an unavailable store
    would; then D is whole again."""
    resources = world.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)

    async def refusing(_self: object, _facts: ExtractionFacts) -> RecordedExtraction:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional store is away.")

    with monkeypatch.context() as patched:
        patched.setattr(type(resources.knowledge.extractions), "record", refusing)
        annotated(world)


def test_a_failed_recording_is_listed_until_it_is_recorded_again(
    api_world: ApiWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = api_world
    client = world.client
    failed_recording(world, monkeypatch)
    extractions = f"/api/projects/{world.project_id}/knowledge-data/extractions"
    assert each(ok(client.get(extractions, headers=world.headers)), "items") == [], "not recorded"
    entries = each(
        ok(client.get(f"/api/threads/{world.thread_id}/entries", headers=world.headers)), "entries"
    )
    problems = [entry for entry in entries if at(entry, "payload", "kind") == "problem"]
    (problem,) = problems
    unrecorded = f"/api/threads/{world.thread_id}/knowledge-data/unrecorded"

    (item,) = each(ok(client.get(unrecorded, headers=world.headers)), "items")
    assert at(item, "problem_entry") == at(problem, "number")
    output = int(str(at(item, "output_entry")))
    assert output < int(str(at(problem, "number"))), "the problem follows the output it names"

    recorded = ok(
        client.post(
            f"/api/threads/{world.thread_id}/entries/{output}/knowledge-data", headers=world.headers
        )
    )
    (summary,) = each(ok(client.get(extractions, headers=world.headers)), "items")
    assert at(summary, "source") == at(recorded, "source")
    assert each(ok(client.get(unrecorded, headers=world.headers)), "items") == [], "recorded now"
    again = ok(
        client.post(
            f"/api/threads/{world.thread_id}/entries/{output}/knowledge-data", headers=world.headers
        )
    )
    assert at(again, "source") == at(recorded, "source"), "the same output gives its first record"

    # What recording reads beside the log (a label list, a turn's provenance) failing later
    # does not make the recorded output look unrecorded again (review round 1, finding 1).
    async def unreadable(*_arguments: object) -> None:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional label list is away.")

    monkeypatch.setattr(KnowledgeHandoff, "facts_at", unreadable)
    assert each(ok(client.get(unrecorded, headers=world.headers)), "items") == [], "still recorded"


def test_only_a_reader_of_the_run_gets_its_list_and_only_of_that_run(
    api_world: ApiWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = api_world
    client = world.client
    failed_recording(world, monkeypatch)
    unrecorded = f"/api/threads/{world.thread_id}/knowledge-data/unrecorded"
    (item,) = each(ok(client.get(unrecorded, headers=world.headers)), "items")
    reader, _ = member(world, "bo.reader@example.invalid", SystemGroup.READERS)
    outsider, _ = member(world, "cy.outsider@example.invalid", None)
    for headers in (reader, outsider):
        reads_run = client.get(f"/api/threads/{world.thread_id}", headers=headers).status_code
        listed = client.get(unrecorded, headers=headers)
        assert listed.status_code == reads_run, listed.text
        if reads_run != 200:
            assert listed.json()["code"] == "resource_not_found"
        record = client.post(
            f"/api/threads/{world.thread_id}/entries/{at(item, 'output_entry')}/knowledge-data",
            headers=headers,
        )
        assert record.status_code in {403, 404}, record.text
    assert each(ok(client.get(unrecorded, headers=world.headers)), "items") == [item], (
        "nobody recorded it"
    )

    facts = facts_of(world.thread_body)
    started = {
        "title": "A second fictional Run",
        "workflow": workflow_of(world.thread_body),
        "bindings": facts["bindings"],
        "settings": facts["settings"],
        "client_request_id": "second-run",
    }
    other = ok(
        client.post(
            f"/api/projects/{world.project_id}/threads", headers=world.headers, json=started
        ),
        201,
    )
    elsewhere = f"/api/threads/{at(other, 'thread_id')}/knowledge-data/unrecorded"
    assert each(ok(client.get(elsewhere, headers=world.headers)), "items") == [], (
        "another Run's failure is not its"
    )
