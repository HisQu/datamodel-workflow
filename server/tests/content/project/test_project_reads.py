"""Spec: content.md, "Provided interface", `reads_for`: a content version or change set that a step
is given, freshly or by a recorded answer, is opened as one of the Run's project. One of another
project, one nothing has and one of another kind get one `resource_not_found` naming only what was
sent, before anything they name is opened or checked; the project's own are read.
Real services over real repositories, records in memory; fictional content only."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest
import pytest_asyncio

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.corpus import CorpusImportRequest, ImportMode
from dmw.content.public.process import ValueKind
from dmw.content.public.project import CheckStart, CreateItem
from dmw.content.public.versioning import ChangeSetOrigin, CollectionKind
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.content.versioning.pygit2_store import Pygit2VersionStoreProvider
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, ThreadId, TurnId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.human_answers import answer_outputs
from dmw.threads.domain.turn_entries import ChangeSetResult, InstanceDataSet
from dmw.threads.preparation.change_set_inputs import change_set_with_items
from dmw.threads.preparation.step_catalogue.catalogue import (
    CHECK_REPORT_OUTPUT,
    CHECKED_CHANGE_SET_INPUT,
    CHECKED_INSTANCE_DATA_INPUT,
    SAVED_ANNOTATIONS_INPUT,
    SAVED_CHANGE_SET,
)
from dmw.threads.preparation.turn_inputs import InputContext, slot_value
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.change_set_keys import step_change_set_key
from dmw.threads.services.tool_turns.check_tool import check_outputs
from dmw.threads.services.tool_turns.save_annotations_tool import save_annotations_outputs
from tests.content.conflicts.test_conflict_check import CORE, EX, _core
from tests.content.fictional_corpora import REGISTER_RECORDS, REGISTER_SEGMENTATION
from tests.content.fictional_definitions import ANNOTATION_PROMPT, LABELS
from tests.content.process.test_project_libraries import AUTHOR, bindings_artifact, merged
from tests.content.project.test_model_version_checks import EngineRuns
from tests.support import admit_any_pins
from tests.threads.tool_turn_log import built_in_tool_request

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import CollectionId
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.preparation.turn_builder import TurnPlan
    from tests.content.in_memory_records import InMemoryContentRecords

THREAD: Final = ThreadId.generate()
STEP: Final = "save"
UNUSED: Final = GitObjectId("e" * 40)


@dataclass(frozen=True, slots=True, kw_only=True)
class Holding:
    """What one project holds."""

    project: ProjectId
    version: CollectionVersionRef
    """An older version of its content, with the fictional ontology."""
    change_set: ChangeSetId
    head: str
    corpus_version: CollectionVersionRef
    document: str
    corpus_change_set: ChangeSetId


async def _holding(content: ContentModule) -> Holding:
    project = ProjectId.generate()
    await merged(content, project, [CreateItem(_core(CORE))])
    version = await content.project_content.latest_version(project)
    await merged(content, project, [CreateItem(LABELS)])
    proposed = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional prompt",
        edits=[CreateItem(ANNOTATION_PROMPT)],
        actor=AUTHOR,
        client_key=step_change_set_key(THREAD, STEP, SAVED_CHANGE_SET),
        admit_pins=admit_any_pins,
    )
    corpus = await content.corpora.create_corpus(
        project_id=project, name="Register", segmentation=REGISTER_SEGMENTATION, actor=AUTHOR
    )
    first, second = (
        CorpusImportRequest(records=(record,), mode=ImportMode.UPSERT, segmentation=None)
        for record in REGISTER_RECORDS[:2]
    )
    filled = await content.corpora.import_documents(
        corpus_id=corpus.record.collection_id, request=first, expected_version=None, actor=AUTHOR
    )
    opened = await content.corpora.open_document_in_version(
        filled.version, filled.added_item_ids[0]
    )
    update = await content.corpus_change_sets.propose_import(
        corpus_id=corpus.record.collection_id,
        request=second,
        title="A second entry",
        actor=AUTHOR,
        origin=ChangeSetOrigin(()),
        provenance=None,
    )
    assert update is not None
    return Holding(
        project=project,
        version=version,
        change_set=proposed.record.change_set_id,
        head=str(proposed.diff.head),
        corpus_version=filled.version,
        document=str(opened.reference),
        corpus_change_set=update.record.change_set_id,
    )


@dataclass(frozen=True, slots=True)
class Two:
    content: ContentModule
    own: Holding
    other: Holding


@pytest_asyncio.fixture
async def two(content_module: ContentModule) -> Two:
    return Two(content_module, await _holding(content_module), await _holding(content_module))


class Work:
    """What a call did: the repositories it opened, the check engine's runs and the check and
    conflict check runs it stored."""

    def __init__(self, patch: pytest.MonkeyPatch, records: InMemoryContentRecords) -> None:
        self._engine, self._records = EngineRuns(patch), records
        self.opened: set[CollectionId] = set()
        real = Pygit2VersionStoreProvider.open

        def opening(
            provider: Pygit2VersionStoreProvider, collection_id: CollectionId
        ) -> VersionStore:
            self.opened.add(collection_id)
            return real(provider, collection_id)

        patch.setattr(Pygit2VersionStoreProvider, "open", opening)

    def checks(self) -> tuple[int, int, int]:
        records = self._records
        return self._engine.count, len(records.check_runs.runs), len(records.conflict_checks.runs)


@pytest.fixture
def work(
    two: Two, monkeypatch: pytest.MonkeyPatch, content_records: InMemoryContentRecords
) -> Work:
    assert two.own.project != two.other.project  # both projects stand before the count starts
    return Work(monkeypatch, content_records)


def _request(own: Holding, **given: tuple[ValueKind, JsonValue]) -> ToolTurnRequestedPayload:
    request = built_in_tool_request(TurnId.generate(), step_key=STEP, based_on_entry=4)
    inputs = {
        name: ToolValue(kind=kind, value=value, digest=tool_value_digest(value))
        for name, (kind, value) in given.items()
    }
    bound = {"content_version": str(own.version)}
    return request.model_copy(
        update={
            "run": request.run.model_copy(update={"inputs": inputs}),
            "versions_used": request.versions_used.model_copy(update=bound),
        }
    )


async def _checked(content: ContentModule, own: Holding, value: JsonValue) -> JsonValue:
    request = _request(own, **{CHECKED_CHANGE_SET_INPUT: (ValueKind.CHANGE_SET, value)})
    outputs = await check_outputs(content, request, project_id=own.project)
    return outputs[CHECK_REPORT_OUTPUT].value


async def _data_checked(content: ContentModule, own: Holding, value: JsonValue) -> JsonValue:
    request = _request(own, **{CHECKED_INSTANCE_DATA_INPUT: (ValueKind.INSTANCE_DATA, value)})
    outputs = await check_outputs(content, request, project_id=own.project)
    return outputs[CHECK_REPORT_OUTPUT].value


async def _sent_to_the_pc(content: ContentModule, own: Holding, value: JsonValue) -> JsonValue:
    return await change_set_with_items(
        content, own.version, value, project_id=own.project, kinds=None
    )


async def _saved(
    content: ContentModule, own: Holding, value: JsonValue, *, given: bool = True
) -> JsonValue:
    marks: JsonValue = {
        "document": own.document,
        "label_list": f"{own.document.partition('@')[0]}@{UNUSED}",
        "annotations": [],
    }
    inputs = {SAVED_ANNOTATIONS_INPUT: (ValueKind.ANNOTATIONS, marks)}
    if given:
        inputs[SAVED_CHANGE_SET] = (ValueKind.CHANGE_SET, value)
    outputs = await save_annotations_outputs(
        content, _request(own, **inputs), project_id=own.project, thread_id=THREAD
    )
    return outputs[SAVED_CHANGE_SET].value


async def _saved_by_key(content: ContentModule, own: Holding, value: JsonValue) -> JsonValue:
    """The save given no change set, whose earlier one is recorded as the one `value` names."""
    assert isinstance(value, dict)
    named = ChangeSetId.parse(str(value["change_set_id"]))
    record = SimpleNamespace(change_set_id=named, proposal_ready=True, open_for_commits=True)

    async def keyed_change_set(*_: object) -> SimpleNamespace:
        return record

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(ProjectChangeSetService, "keyed_change_set", keyed_change_set)
        return await _saved(content, own, value, given=False)


type Step = Callable[[ContentModule, Holding, JsonValue], Awaitable[JsonValue]]


def _change_set(change_set_id: ChangeSetId, head: str) -> ChangeSetResult:
    return ChangeSetResult(output_kind="change_set", change_set_id=str(change_set_id), head=head)


def _data(own: Holding, model: CollectionVersionRef) -> InstanceDataSet:
    triple = f"<urn:dmw:entity:ada> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{EX}Monk> ."
    statement: JsonValue = {
        "triples": [triple],
        "evidence": [{"segment": f"{own.document}#head", "start": 0, "end": 6, "quote": "Ortwin"}],
        "note": "",
    }
    return InstanceDataSet.stored(
        {"document": own.document, "model": str(model), "statements": [statement]}
    )


def _given(result: ChangeSetResult | InstanceDataSet) -> JsonValue:
    return result.model_dump(mode="json", exclude={"output_kind"})


def _from_the_log(result: ChangeSetResult | InstanceDataSet) -> JsonValue:
    """The value a step wired to a person's answer gets from the answer's stored entry."""
    answer = HumanInputPayload(
        kind="human_input", answers_entry=3, comment=None, choice=None, result=result
    )
    stored = HumanInputPayload.model_validate_json(answer.model_dump_json())
    outputs = {("review", part): out for part, out in answer_outputs(4, stored).items()}
    view = SimpleNamespace(outputs=outputs, handed_on={})
    wired = SimpleNamespace(key=STEP, input_bindings={"given": ("review", "result")})
    context = InputContext(
        view=cast("PathView", view),
        outline=cast("WorkflowOutline", SimpleNamespace(step=lambda _key: wired)),
        path=(),
        plan=cast("TurnPlan", SimpleNamespace(input_entries={}, step_key=STEP)),
    )
    read = slot_value(context, "given")
    assert read is not None
    return read[1]


async def _refused(
    reading: Awaitable[object], work: Work, details: dict[str, str], may_open: set[CollectionId]
) -> str:
    """The refusal's text, once it is `resource_not_found` with `details` alone and the call
    opened no other repository than `may_open` and ran and stored no check."""
    work.opened.clear()
    before = work.checks()
    with pytest.raises(DmwError) as refused:
        await reading
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert refused.value.details == details
    assert work.opened <= may_open
    assert work.checks() == before
    return str(refused.value)


@pytest.mark.asyncio
@pytest.mark.parametrize("step", [_checked, _sent_to_the_pc, _saved, _saved_by_key])
async def test_a_step_reads_a_change_set_of_its_runs_project_only(
    two: Two, work: Work, step: Step
) -> None:
    content, own, other = two.content, two.own, two.other
    # The save reads its own document before it asks for the change set.
    may_open = {own.corpus_version.collection_id} if step in {_saved, _saved_by_key} else set()
    others = _change_set(other.change_set, other.head)
    never = _change_set(ChangeSetId.generate(), other.head)
    of_a_corpus = _change_set(own.corpus_change_set, own.head)
    told: set[str] = set()
    for sent, value in (
        (others, _given(others)),
        (others, _from_the_log(others)),
        (never, _given(never)),
        (of_a_corpus, _given(of_a_corpus)),
    ):
        details = {"resource_kind": "change_set", "change_set_id": sent.change_set_id}
        told.add(await _refused(step(content, own, value), work, details, may_open))
    assert len(told) == 1

    read = await step(content, own, _from_the_log(_change_set(own.change_set, own.head)))

    assert isinstance(read, dict)
    assert read["change_set_id"] == str(own.change_set)
    if step is _sent_to_the_pc:
        items = read["items"]
        assert isinstance(items, list)
        (item,) = items
        assert isinstance(item, dict)
        assert item["content"] == ANNOTATION_PROMPT.model_dump(mode="json")


@pytest.mark.asyncio
async def test_a_step_checks_instance_data_at_a_content_version_of_its_runs_project_only(
    two: Two, work: Work
) -> None:
    content, own, other = two.content, two.own, two.other
    library = ProjectId.generate()
    await merged(content, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    pinned = await content.project_content.latest_version(library)
    pin = bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(pinned)})
    await merged(content, own.project, [CreateItem(pin)])
    never = CollectionVersionRef(own.version.collection_id, UNUSED)
    others = _data(own, other.version)
    told: set[str] = set()
    for model, value in (
        (other.version, _given(others)),
        (other.version, _from_the_log(others)),
        (never, _given(_data(own, never))),
        (own.corpus_version, _given(_data(own, own.corpus_version))),
        (pinned, _given(_data(own, pinned))),
    ):
        details = {"resource_kind": "collection_version", "reference": str(model)}
        # Whether the project's content has a commit is read from its own repository.
        may_open = {own.version.collection_id} if model == never else set()
        told.add(await _refused(_data_checked(content, own, value), work, details, may_open))
    assert len(told) == 1

    report = await _data_checked(content, own, _from_the_log(_data(own, own.version)))

    assert isinstance(report, dict)
    assert (report["version"], report["problems"]) == (str(own.version), [])


@pytest.mark.asyncio
async def test_each_change_set_read_of_a_project_answers_for_its_own_only(
    two: Two, work: Work
) -> None:
    content, own, other = two.content, two.own, two.other
    reads = content.reads_for(own.project)
    never, head = ChangeSetId.generate(), GitObjectId(own.head)
    of_content = (other.change_set, never, own.corpus_change_set)
    of_corpora = (other.corpus_change_set, never, own.change_set)
    told: set[str] = set()
    for sent, reading in (
        *((each, reads.change_set(each)) for each in of_content),
        *((each, reads.touched_items(each)) for each in of_content),
        *((each, reads.run_checks(each, CheckStart.REQUESTED)) for each in of_content),
        *(
            (each, reads.change_set_head(each, CollectionKind.PROJECT_CONTENT))
            for each in of_content
        ),
        *((each, reads.changes_between(each, since=head, until=head)) for each in of_content),
        *((each, reads.corpus_change_set(each)) for each in of_corpora),
        *((each, reads.change_set_head(each, CollectionKind.CORPUS)) for each in of_corpora),
    ):
        details = {"resource_kind": "change_set", "change_set_id": str(sent)}
        told.add(await _refused(reading, work, details, set()))
    assert len(told) == 1

    (touched,) = await reads.touched_items(own.change_set)
    (shown,) = (await reads.change_set(own.change_set)).diff.items
    assert await reads.change_set_head(own.change_set, CollectionKind.PROJECT_CONTENT) == head
    assert touched.item_id == shown.item_id
    update = await reads.corpus_change_set(own.corpus_change_set)
    assert (update.corpus.project_id, len(update.documents)) == (own.project, 1)


@pytest.mark.asyncio
async def test_a_change_set_read_for_no_project_names_the_kind_it_is_not(two: Two) -> None:
    """Read for no project, as a person's routes read it, the answer says which kind it is not."""
    content, own = two.content, two.own
    for reading, kind in (
        (content.project_change_sets.change_set_view(own.corpus_change_set), "a project's content"),
        (content.corpus_change_sets.view(own.change_set), "a corpus"),
    ):
        with pytest.raises(DmwError) as refused:
            await reading
        assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
        assert refused.value.message == f"No change set of {kind} has this ID."
