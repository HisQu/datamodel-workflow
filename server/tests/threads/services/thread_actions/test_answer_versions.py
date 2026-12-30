"""Spec: threads.md, checks on human structured answers: an answer and a talk name only versions
their step's request showed. Any other version gets one refusal, before anything the result names
is read; a step that asks for no result takes none. A review of a change set keeps that change
set, whose head a saved edit moves, and an import merges only rules of the Run's project.
Through the real services over a disposable MongoDB; fictional entries only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.process.bindings import ModuleKind
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.project import CreateItem, ProjectItemKind, RemoveItem
from dmw.content.services.change_sets.change_sets import ChangeSetService
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.domain.entries import HumanInputPayload, ProblemPayload, user_author
from dmw.threads.domain.turn_entries import AnnotationSet, ChangeSetResult
from dmw.threads.services.thread_log.log import EntryDraft, ThreadLog
from dmw.threads.services.tool_turns.corpus_import_merges import CorpusImportMerges
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import bindings_artifact, merged
from tests.support import admit_any_pins
from tests.threads.batch_support import annotate_and_finish, settle, started_turns
from tests.threads.curation_support import FakeCuration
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

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.domain.turn_record import TurnRecord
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
        client_key=f"answer-{request_entry}",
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


def _saved(view: ChangeSetView) -> ChangeSetResult:
    identity, head = str(view.record.change_set_id), str(view.diff.head)
    return ChangeSetResult(output_kind="change_set", change_set_id=identity, head=head)


async def _proposed(world: World, project: ProjectId, name: str) -> ChangeSetResult:
    """An open change set of `project` that adds a label list `name`."""
    return _saved(
        await world.content.project_change_sets.propose_change_set(
            project_id=project,
            title=name,
            edits=[CreateItem(LABELS.model_copy(update={"name": name}))],
            actor=world.host,
            admit_pins=admit_any_pins,
        )
    )


async def _change_set_review(world: World) -> tuple[ThreadId, int, ChangeSetResult]:
    """A Run whose person saved a change set and whose review of it waits."""
    given: JsonValue = {"marks": {"accepts": ["change_set"], "required": True}}
    proposal = Proposal(world)
    edit = await proposal.add(review_step({"kind": "propose_change"}, {}))
    review = await proposal.add(review_step(REVIEW, given))
    wired: JsonValue = {"marks": {"from_step": "edit", "part": "result"}}
    thread_id = await start_run(world, proposal, [use("edit", edit), use("review", review, wired)])
    edit_entry, _ = await waiting_request(world, thread_id)
    shown = await _proposed(world, world.project_id, "Shown")
    await _answer(world, thread_id, edit_entry, shown)
    review_entry, _ = await waiting_request(world, thread_id)
    return thread_id, review_entry, shown


async def test_a_review_of_a_change_set_keeps_it_and_takes_its_moved_head(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with connected(world):
        thread_id, request_entry, shown = await _change_set_review(world)
        others = [
            await _proposed(world, world.project_id, "Other"),
            await _proposed(world, ProjectId.generate(), "Foreign"),
            shown.model_copy(update={"change_set_id": str(ChangeSetId.generate())}),
        ]
        opened: set[str] = set()
        read = ChangeSetService.change_set

        async def recorded(self: ChangeSetService, change_set_id: ChangeSetId) -> ChangeSetRecord:
            opened.add(str(change_set_id))
            return await read(self, change_set_id)

        monkeypatch.setattr(ChangeSetService, "change_set", recorded)
        told = {
            await _refused(_answer(world, thread_id, request_entry, named))
            for named in (*others, shown.model_copy(update={"collection": "corpus"}))
        }
        await settle(world)
        assert len(told) == 1, "one refusal, whatever the answer names"
        assert opened.isdisjoint(named.change_set_id for named in others), "none read or checked"

        view = await world.content.project_change_sets.commit_item_edits(
            ChangeSetId.parse(shown.change_set_id),
            expected_head=GitObjectId.parse(shown.head),
            edits=[CreateItem(LABELS.model_copy(update={"name": "Added in review"}))],
            actor=world.host,
            admit_pins=admit_any_pins,
        )
        moved = _saved(view)
        assert moved.head != shown.head
        answer = (await _answer(world, thread_id, request_entry, moved)).payload
        assert isinstance(answer, HumanInputPayload)
        assert answer.result == moved


async def test_an_import_merges_only_rules_of_the_runs_project(world: World) -> None:
    """The rules are the ones an answer in the Run's log names."""
    async with connected(world):
        thread_id, request_entry, own = await _change_set_review(world)
        content, other = world.content, ProjectId.generate()
        foreign = await _proposed(world, other, "Foreign")
        main = await content.project_content.latest_version(other)
        thread = (await world.threads.runner.load(thread_id)).thread
        storage, curation = world.threads.storage, FakeCuration(curators={world.host})
        log = ThreadLog(storage, events=EventBus(), now=world.clock.now, retry_limit=3)
        merges = CorpusImportMerges(content, storage, log, curation)
        turn = cast("TurnRecord", SimpleNamespace(project_id=world.project_id, thread_id=thread_id))

        payload = HumanInputPayload(
            kind="human_input",
            answers_entry=request_entry,
            comment=None,
            choice="merge",
            result=foreign,
        )
        draft = EntryDraft(author=user_author(world.host), payload=payload)
        number = (await log.append(thread, draft, expected_last=None)).entry.number
        stored = await storage.entries.find(thread_id, number)
        assert stored is not None
        answer = stored.entry().payload
        assert isinstance(answer, HumanInputPayload)
        assert isinstance(answer.result, ChangeSetResult)

        async def merge(rules: ChangeSetResult) -> bool:
            return await merges._merged_rules(  # noqa: SLF001 - the step's own merge of the rules
                curation, turn, world.host, rules, "Fictional."
            )

        async def state(named: ChangeSetResult) -> ChangeSetState:
            record = await content.change_sets.change_set(ChangeSetId.parse(named.change_set_id))
            return record.state

        with pytest.raises(DmwError) as refused:
            await merge(answer.result)
        assert refused.value.code is ErrorCode.OUTPUT_INVALID
        assert await state(foreign) is ChangeSetState.OPEN
        assert await content.project_content.latest_version(other) == main

        assert await merge(own)
        assert await state(own) is ChangeSetState.MERGED
