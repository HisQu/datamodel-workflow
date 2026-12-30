"""Spec: threads.md, checks on human structured answers: an answer and a talk name only versions
their step's request showed. Any other version gets one refusal, before anything the result names
is read; a step that asks for no result takes none.
Through the real services over a disposable MongoDB; fictional entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.project import CreateItem, ProjectItemKind, RemoveItem
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import HumanInputPayload, ProblemPayload
from dmw.threads.domain.turn_entries import AnnotationSet
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import bindings_artifact, merged
from tests.threads.batch_support import annotate_and_finish, settle, started_turns
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use
from tests.threads.services.thread_actions.review_talk_support import (
    review_step,
    start_run,
    talk,
    talk_step,
    waiting_request,
)
from tests.threads.services.turns.test_fork_point_binding import _instance_data

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.turn_entries import StructuredOutput
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

REVIEW: Final[dict[str, JsonValue]] = {
    "kind": "review_output",
    "input": "marks",
    "comment": "optional",
}
TEXT: Final[dict[str, JsonValue]] = {"kind": "text"}
CHOICE: Final[dict[str, JsonValue]] = {
    "kind": "choice",
    "options": [{"key": "done", "label": "Done"}],
}


async def _asked(
    world: World,
    socket: FakeConnectorSocket,
    proposal: Proposal,
    response: dict[str, JsonValue],
    labels: str,
) -> tuple[ThreadId, int, AnnotationSet]:
    """A Run whose agent marked a place by `labels` and whose person step waits with those marks:
    the Run, the step's request and the marks it shows."""
    prompt = await proposal.add(ANNOTATION_PROMPT)
    agent = await proposal.add(annotation_step(prompt, labels.partition("@")[0], required=True))
    marks: JsonValue = {"marks": {"accepts": ["annotations"], "required": True}}
    person = await proposal.add(review_step(response, marks))
    wired: JsonValue = {"marks": {"from_step": "annotate", "part": "result"}}
    steps = [use("annotate", agent), use("person", person, wired)]
    thread_id = await start_run(world, proposal, steps)
    await socket.wait_for("turn.start")
    await annotate_and_finish(world, socket, started_turns(socket)[0], place="Nirgendwo")
    await settle(world, socket)
    request_entry, request = await waiting_request(world, thread_id)
    shown = request.inputs[0].value
    assert isinstance(shown, AnnotationSet)
    return thread_id, request_entry, shown


async def _answer(
    world: World, thread_id: ThreadId, request_entry: int, result: StructuredOutput
) -> ThreadEntry:
    return await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=request_entry,
        comment="Checked.",
        choice="done",
        result=result,
        client_key="answer",
        actor=world.host,
    )


async def _refused(sending: Awaitable[ThreadEntry]) -> str:
    """Everything the person is told."""
    with pytest.raises(DmwError) as refused:
        await sending
    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    return f"{refused.value} {dict(refused.value.details)}"


async def _others(world: World) -> dict[str, tuple[str, str, str]]:
    """For each place of a result: a version another project holds, one it removed (of its
    content, a commit it lacks) and one that never was."""
    content, other = world.content, ProjectId.generate()
    corpus = await content.corpora.create_corpus(
        project_id=other, name="Other", segmentation=REGISTER_SEGMENTATION, actor=world.host
    )
    documents: list[str] = []
    for record in REGISTER_RECORDS[:2]:  # the second import takes the first entry out
        held = await content.corpora.import_documents(
            corpus_id=corpus.record.collection_id,
            request=CorpusImportRequest(
                records=(record,), mode=ImportMode.REPLACE_ALL, segmentation=None
            ),
            expected_version=None,
            actor=world.host,
        )
        (added,) = held.added_item_ids
        opened = await content.corpora.open_document_in_version(held.version, added)
        documents.append(str(opened.reference))
    lists = [LABELS.model_copy(update={"name": name}) for name in ("Kept", "Removed")]
    view = await merged(content, other, [CreateItem(each) for each in lists])
    kept, removed = (new_reference(view, ProjectItemKind.LABEL_LIST, each.name) for each in lists)
    await merged(
        content, other, [RemoveItem(ProjectItemKind.LABEL_LIST, VersionRef.parse(removed).item_id)]
    )
    held_model = await content.project_content.latest_version(other)
    never = f"{ItemId.generate()}@{'e' * 40}"
    return {
        "document": (documents[1], documents[0], never),
        "label_list": (kept, removed, never),
        "model": (str(held_model), f"{held_model.collection_id}@{'f' * 40}", never),
    }


def _naming(shown: AnnotationSet, place: str, version: str) -> list[StructuredOutput]:
    """Results that name `version` in `place`: for a document, also with a quote it lacks."""
    if place == "label_list":
        return [shown.model_copy(update={"label_list": version})]
    if place == "model":
        data = _instance_data("Ada")
        return [data.model_copy(update={"document": shown.document, "model": version})]
    (mark,) = shown.annotations
    moved = mark.model_copy(update={"segment": mark.segment.replace(shown.document, version)})
    lacking = moved.model_copy(update={"quote": "Absent"})
    return [
        shown.model_copy(update={"documents": (shown.document, version)}),
        *(
            shown.model_copy(update={"document": version, "annotations": (each,)})
            for each in (moved, lacking)
        ),
    ]


@pytest.mark.parametrize(
    ("response", "reason"),
    [
        (REVIEW, "must keep the reviewed result's kind and versions"),
        (TEXT, "is answered without a result"),
        (CHOICE, "is answered without a result"),
    ],
)
async def test_an_answer_and_a_talk_name_only_versions_their_request_showed(
    world: World, response: dict[str, JsonValue], reason: str
) -> None:
    async with connected(world) as socket:
        proposal = Proposal(world)
        labels = await proposal.add(LABELS)
        if response is REVIEW:
            response = {**response, "talk": await talk_step(proposal)}
        thread_id, request_entry, shown = await _asked(world, socket, proposal, response, labels)
        others = await _others(world)
        before = (await world.threads.runner.load(thread_id)).view.last_number
        answers: set[str] = set()
        talks: set[str] = set()
        for place, versions in others.items():
            for result in (each for version in versions for each in _naming(shown, place, version)):
                answers.add(await _refused(_answer(world, thread_id, request_entry, result)))
                talks.add(await _refused(talk(world, thread_id, request_entry, result)))
        # The same words for every place and every version, and none of them the version's.
        (answered,), (talked,) = answers, talks
        assert reason in answered
        named = {version.partition("@")[0] for versions in others.values() for version in versions}
        assert not any(name in answered + talked for name in named)
        # A refused answer records nothing; each refused talk the same problem.
        path = (await world.threads.runner.load(thread_id)).path
        recorded = [entry.payload for entry in path if entry.number > before]
        assert isinstance(recorded[0], ProblemPayload)
        assert all(payload == recorded[0] for payload in recorded)
        assert not any(name in recorded[0].model_dump_json() for name in named)


async def test_a_review_is_answered_after_the_project_left_the_library_it_used(
    world: World,
) -> None:
    content, library = world.content, ProjectId.generate()
    await merged(content, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    published = await merged(content, library, [CreateItem(LABELS)])
    labels = new_reference(published, ProjectItemKind.LABEL_LIST, LABELS.name)
    pin = {str(library): str(await content.project_content.latest_version(library))}
    async with connected(world) as socket:
        proposal = Proposal(world)
        pinned = await proposal.add(bindings_artifact(ModuleKind.PROJECT, libraries=pin))
        thread_id, request_entry, shown = await _asked(world, socket, proposal, REVIEW, labels)
        assert shown.label_list == labels
        left = Proposal(world)
        unpinned = bindings_artifact(ModuleKind.PROJECT)
        await left.replace(VersionRef.parse(pinned).item_id, unpinned)
        await left.merge()
        with pytest.raises(DmwError):
            await content.collection_versions.require_in_project(
                world.project_id, VersionRef.parse(labels)
            )

        marks = tuple(mark.model_copy(update={"label": "person"}) for mark in shown.annotations)
        edited = shown.model_copy(update={"annotations": marks})
        answer = (await _answer(world, thread_id, request_entry, edited)).payload
        assert isinstance(answer, HumanInputPayload)
        assert answer.result == edited
