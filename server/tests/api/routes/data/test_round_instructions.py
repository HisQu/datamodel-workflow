"""Spec: a reader of a reading round gets the instruction files the extraction of its results was
given, each in the version it was given then (knowledge-data.md, "As built: reading rounds";
PRV-183; issue #350 row 1), without being able to open the Run, and only those they may read.
Every module real on a disposable MongoDB; fictional people and texts only."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest

from dmw.api.resources import ApplicationResources
from dmw.data import KNOWLEDGE_DATA_CURATION_KIND, CarriedForwardGeneration, HumanGeneration
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from tests.api.project_groups import curate_kind, let_sole_curators_merge
from tests.api.routes.data.instruction_files import (
    ContentAuthor,
    binding,
    markdown,
    skill_bundling,
)
from tests.api.routes.data.knowledge_world import member, ok
from tests.api.routes.data.test_reading_round_routes import _label_list
from tests.api.threads_setup import connected_connector, receive_until
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_reading_rounds import _two_statements
from tests.support import at, each, facts_of
from tests.threads.fictional_threads import one_step_workflow

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.data import ExtractionFacts
    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration


def _author(world: ApiWorld) -> ContentAuthor:
    session = ok(world.client.get("/api/accounts/sessions/current", headers=world.headers))
    author = str(at(session, "user", "id"))
    return ContentAuthor(world.client, world.headers, world.project_id, author)


def _reader_without_runs(world: ApiWorld) -> tuple[dict[str, str], str]:
    """A member whose one group lets them view the project, not see others' Runs."""
    ada, ada_id = member(world, "ada.reader@example.invalid", None)
    made = ok(
        world.client.post(
            f"/api/projects/{world.project_id}/groups",
            headers=world.headers,
            json={"name": "Round readers", "grants": [{"permission": "view", "item_kind": None}]},
        ),
        201,
    )
    joined = world.client.post(
        f"/api/accounts/groups/{at(made, 'group_id')}/members",
        headers=world.headers,
        json={"user_id": ada_id},
    )
    assert joined.status_code == 204, joined.text
    return ada, ada_id


def _record(world: ApiWorld, facts: ExtractionFacts) -> str:
    resources = world.client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)
    assert world.client.portal is not None
    world.client.portal.call(partial(resources.knowledge.extractions.record, facts))
    return str(facts.key)


def _made(
    world: ApiWorld, entry: int, step: str, content_version: str, *read: str
) -> ExtractionFacts:
    """An agent's result in the world's Run, by `step` at `content_version`, that read `read`."""
    facts = _two_statements()
    generation = facts.generation.model_copy(
        update={
            "step": step,
            "content_version": content_version,
            "references_read": (fictional.DOCUMENT, f"{fictional.DOCUMENT}#entry.1", *read),
        }
    )
    return facts.model_copy(
        update={
            "project_id": world.project_id,
            "thread_id": world.thread_id,
            "output_entry": entry,
            "generation": generation,
        }
    )


def _extracted(world: ApiWorld, step: str, values: dict[str, str], *read: str) -> ExtractionFacts:
    """A result of a real Run of a Workflow of `step`, started with `values`: what its agent was
    asked is in the Run's log; `read` is what the result records as read."""
    facts = facts_of(world.thread_body)
    bindings = facts["bindings"]
    assert isinstance(bindings, dict)
    author = _author(world)
    content = one_step_workflow(step, start="automatic").model_dump(mode="json")
    workflow = author.merge({"operation": "create", "content": content})[0]
    started = ok(
        world.client.post(
            f"/api/projects/{world.project_id}/threads",
            headers=world.headers,
            json={
                "title": "Extract by the guide",
                "workflow": workflow,
                "bindings": {**bindings, "content_version": author.latest()},
                "settings": facts["settings"],
                "input_values": values,
                "client_request_id": "start-guided",
            },
        ),
        201,
    )
    run = str(started["thread_id"])
    with connected_connector(world) as connector:
        attached = world.client.post(
            f"/api/threads/{run}/attach",
            json={"connector_id": world.connector_id},
            headers=world.headers,
        )
        assert attached.status_code == 200, attached.text
        receive_until(connector, "turn.start")
    log = ok(world.client.get(f"/api/threads/{run}/entries", headers=world.headers))
    [request] = [
        entry for entry in each(log, "entries") if at(entry, "payload", "kind") == "turn_requested"
    ]
    number = int(str(at(request, "number")))
    made = _made(world, number + 2, step, author.latest(), *read)
    asked = {"turn_id": at(request, "payload", "turn_id"), "request_entry": number}
    generation = made.generation.model_copy(update=asked)
    return made.model_copy(update={"thread_id": run, "generation": generation})


def _closed_project(author: ContentAuthor) -> ContentAuthor:
    """Another project of the author's, which no reader of the round belongs to."""
    created = author.client.post(
        "/api/projects", json={"name": "Closed project"}, headers=author.headers
    )
    return ContentAuthor(author.client, author.headers, str(ok(created, 201)["id"]), author.user_id)


def _open(author: ContentAuthor, reader: str, *documents: Mapping[str, object]) -> str:
    """The path of a round over `documents` that `reader` reads."""
    curate_kind(
        author.client,
        author.headers,
        author.project_id,
        author.user_id,
        KNOWLEDGE_DATA_CURATION_KIND,
    )
    errors, slots = (
        author.merge(_label_list(name, key))[0]
        for name, key in (("Errors", "wrong_value"), ("Slots", "date"))
    )
    opened = ok(
        author.client.post(
            f"/api/projects/{author.project_id}/knowledge-data/reading-rounds",
            headers=author.headers,
            json={
                "title": "Fictional round",
                "annotators": [reader],
                "documents": list(documents),
                "error_types": errors,
                "slot_types": slots,
            },
        ),
        201,
    )
    return f"/api/knowledge-data/reading-rounds/{at(opened, 'round_id')}/documents"


def test_a_reader_gets_each_instruction_file_in_the_version_the_extraction_was_given(
    api_world: ApiWorld,
) -> None:
    client, author = api_world.client, _author(api_world)
    ada, ada_id = _reader_without_runs(api_world)
    files = author.publish("# Guide\n\n1.1 Quote the shortest words.\n")
    first = _made(api_world, 7, files.step, files.content_version, files.conventions, files.table)
    newer = author.rewrite_guide(files, "# Guide\n\n1.1 Quote the whole phrase.\n")
    second = _made(api_world, 9, files.step, author.latest())
    plain = _made(api_world, 13, files.plain_step, files.content_version)
    keys = [_record(api_world, facts) for facts in (first, second, plain)]
    documents = _open(
        author,
        ada_id,
        {"sources": keys[:1]},
        {"sources": keys[:2], "document": fictional.DOCUMENT, "assembled": True},
        {"sources": keys[2:]},
    )

    def given(item: int) -> object:
        return at(ok(client.get(f"{documents}/{item}", headers=ada)), "instructions")

    # The skill and the guide it bundled then; no table, and nothing only a tool call may have read.
    assert given(1) == [files.skill, files.guide]
    # An assembled document whose parts were made before and after the change names both versions.
    assert given(2) == [files.skill, files.guide, newer]
    assert given(3) == [], "a step that was given no instruction file"
    # The reader opens each, and still not the Run.
    for reference in (files.skill, files.guide, newer):
        ok(client.get(f"/api/content/items/{reference}", headers=ada))
    run = client.get(f"/api/threads/{api_world.thread_id}", headers=ada)
    assert run.status_code == 404, run.text


def test_a_reviewed_and_a_carried_result_lead_to_the_extraction_they_come_from(
    api_world: ApiWorld,
) -> None:
    client, author = api_world.client, _author(api_world)
    ada, ada_id = _reader_without_runs(api_world)
    files = author.publish("# Guide\n\n1.1 Quote the shortest words.\n")
    made = _made(api_world, 7, files.step, files.content_version)
    assert made.instance_data is not None
    corrected = made.instance_data.model_copy(update={"entity_root": str(made.key)})
    reviewed = made.model_copy(
        update={
            "output_entry": 11,
            "instance_data": corrected,
            "generation": HumanGeneration(
                kind="human_review",
                step_request_entry=10,
                step_key="review",
                step=fictional.REVIEW_STEP,
                reviewer=fictional.REVIEWER,
                reviewed_output=str(made.key),
            ),
        }
    )
    carried = reviewed.model_copy(
        update={
            "revision": 1,
            "generation": CarriedForwardGeneration(
                revises=str(reviewed.key),
                change_set_id=str(ChangeSetId.generate()),
                impact="unchanged",
                curator=fictional.REVIEWER,
                at=fictional.AT,
                note="",
            ),
        }
    )
    _record(api_world, made)
    sources = [{"sources": [_record(api_world, facts)]} for facts in (reviewed, carried)]
    documents = _open(author, ada_id, *sources)
    for item in (1, 2):
        read = ok(client.get(f"{documents}/{item}", headers=ada))
        assert at(read, "instructions") == [files.skill, files.guide]


def test_a_guide_the_reader_may_read_shows_though_the_skill_that_bundles_it_does_not(
    api_world: ApiWorld,
) -> None:
    """A step and its skill of a library the project no longer pins: the skill bundles the
    project's own guide, by its role."""
    client, author = api_world.client, _author(api_world)
    ada, ada_id = _reader_without_runs(api_world)
    let_sole_curators_merge(client, author.headers, author.project_id, "governance")
    guide = author.merge(markdown("Our guide", "# Guide\n\n1.1 Quote the shortest words.\n"))[0]
    role = "fictional_guide"
    author.merge(binding({role: guide.split("@", maxsplit=1)[0]}))
    library = _closed_project(author)
    skill = library.merge(skill_bundling(guide={"role": role}))[0]
    made = _made(api_world, 7, library.steps(skill)[1], author.latest())
    documents = _open(author, ada_id, {"sources": [_record(api_world, made)]})

    assert client.get(f"/api/content/items/{skill}", headers=ada).status_code == 403
    assert at(ok(client.get(f"{documents}/1", headers=ada)), "instructions") == [guide]
    leads = at(ok(client.get(f"{documents}/1", headers=author.headers)), "instructions")
    assert leads == [skill, guide], "who may read the skill's project sees it too"


def test_a_file_picked_for_the_run_shows_to_who_may_read_it_and_a_search_hit_to_nobody(
    api_world: ApiWorld,
) -> None:
    """The turn's own request says what the agent was given: the file its Run picked for the
    prompt, here a pinned library's, not the step's own. A result's recorded reads also hold
    every hit of a search. Once the project no longer pins the library, only its own readers see
    the file."""
    client, author = api_world.client, _author(api_world)
    ada, ada_id = _reader_without_runs(api_world)
    let_sole_curators_merge(client, author.headers, author.project_id, "governance")
    library = _closed_project(author)
    library.merge(binding(module="library"))
    picked = library.merge(markdown("Conventions for this Run", "# For this Run\n"))[0]
    pins = author.merge(binding(libraries={library.project_id: library.latest()}))[0]
    files = author.publish("# Guide\n\n1.1 Quote the shortest words.\n")
    values = {"annotate.guideline": picked}
    made = _extracted(api_world, files.step, values, picked, files.conventions)
    documents = _open(author, ada_id, {"sources": [_record(api_world, made)]})

    def given(headers: dict[str, str]) -> object:
        return at(ok(client.get(f"{documents}/1", headers=headers)), "instructions")

    assert given(ada) == [files.skill, files.guide, picked]
    assert client.get(f"/api/threads/{made.thread_id}", headers=ada).status_code == 404
    unpinned = {"operation": "replace", "item_id": pins.split("@", maxsplit=1)[0]}
    author.merge({**binding(), **unpinned})
    assert client.get(f"/api/content/items/{picked}", headers=ada).status_code == 403
    assert given(ada) == [files.skill, files.guide]
    assert given(author.headers) == [files.skill, files.guide, picked]


def test_a_result_whose_run_is_gone_names_the_skills_of_its_step(api_world: ApiWorld) -> None:
    client, author = api_world.client, _author(api_world)
    ada, ada_id = _reader_without_runs(api_world)
    files = author.publish("# Guide\n\n1.1 Quote the shortest words.\n")
    made = _made(api_world, 7, files.step, files.content_version, files.conventions)
    gone = made.model_copy(update={"thread_id": fictional.THREAD})
    documents = _open(author, ada_id, {"sources": [_record(api_world, gone)]})

    given = at(ok(client.get(f"{documents}/1", headers=ada)), "instructions")

    assert client.get(f"/api/threads/{gone.thread_id}", headers=author.headers).status_code == 404
    assert given == [files.skill, files.guide]


def test_a_run_whose_log_cannot_be_read_costs_the_reader_no_document(
    api_world: ApiWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, author = api_world.client, _author(api_world)
    ada, ada_id = _reader_without_runs(api_world)
    files = author.publish("# Guide\n\n1.1 Quote the shortest words.\n")
    made = _made(api_world, 7, files.step, files.content_version)
    documents = _open(author, ada_id, {"sources": [_record(api_world, made)]})
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)

    async def broken(*_: object, **__: object) -> None:
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "A fork's parent Thread is missing.")

    monkeypatch.setattr(type(resources.threads.reads), "entries", broken)

    given = at(ok(client.get(f"{documents}/1", headers=ada)), "instructions")
    assert given == [files.skill, files.guide]
