"""Spec: M8, a result's lifecycle (design note of 2 Dec, F1 and F2), on F105's talk with the
agent. A talk never owes an output: one that ends with an answer only, a question back, leaves
the reviewed step done with the result it had, and the review asks again on that result,
showing the person's request and the agent's answer (TR-B1b-04); the next talk continues that
talk's session. A talk's corrected result continues the reviewed result's lineage (K-9,
Q-118 (b)), so accepting it closes the proposal it corrects. Pure, over synthetic logs;
fictional IDs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.data import ExtractionRecord, ResultKey
from dmw.data.knowledge.domain.curation import CurationState, GraphDigests
from dmw.data.knowledge.domain.lineages import lineage_of, proposals_to_supersede
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ItemId, ThreadId, TurnId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.domain.entries import AnsweredTalk, HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.turn_entries import (
    InstanceDataSet,
    OutputKind,
    StepOutputPayload,
    TalkContinuation,
    TalkUse,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.knowledge_recording.service import KnowledgeHandoff
from dmw.threads.preparation.step_drafts import talk_draft
from dmw.threads.preparation.talk_turns import reviewed_agent_turn, with_talk
from dmw.threads.services.thread_reads.reads import TurnProvenance
from tests.threads.log_builder import CONNECTOR, OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.data import ExtractionFacts, ResultReference
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_reads.reads import ThreadReads

_BLOB: Final = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad"
DOCUMENT: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB))
MODEL: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId(_BLOB)
)
TALK_STEP: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId(_BLOB))
REQUEST: Final = "Ortwin is a cleric too: say so."
QUESTION: Final = "Which Ortwin do you mean, the cleric or his nephew?"


def _instance_data() -> InstanceDataSet:
    return InstanceDataSet(
        output_kind="instance_data", document=str(DOCUMENT), model=str(MODEL), statements=()
    )


@dataclass(slots=True)
class _Run:
    """annotate made a result, its review waits, and a talk on that review was requested."""

    log: LogBuilder
    first_request: int
    first_output: StepOutputPayload
    review: int
    talk_turn: TurnId
    talk_request: int


def _talk_requested() -> _Run:
    log = LogBuilder().started(workflow=True)
    log.attached()
    first = TurnId.generate()
    first_request = log.requested(first, step_key="annotate", required=True)
    output_entry = log.step_output(first, _instance_data())
    log.finished(first, first_request, output_entry=output_entry)
    first_output = log.entries[output_entry - 1].payload
    assert isinstance(first_output, StepOutputPayload)
    review = log.human_step("review", reviews=first_output)
    talk = TurnId.generate()
    talk_request = log.requested(talk, step_key="annotate", required=True, supersedes=review)
    entry = log.entries[talk_request - 1]
    payload = entry.payload
    assert isinstance(payload, TurnRequestedPayload)
    used = TalkUse(
        talk_step=str(TALK_STEP),
        review_entry=review,
        earlier_request=first_request,
        reviewed=None,
        request=REQUEST,
        continuation=TalkContinuation.THREAD,
    )
    log.entries[talk_request - 1] = entry.model_copy(
        update={"payload": payload.model_copy(update={"talk": used})}
    )
    return _Run(log, first_request, first_output, review, talk, talk_request)


def _answered_only(run: _Run) -> None:
    """The talk's agent asks back and submits nothing."""
    finished = run.log.finished(run.talk_turn, run.talk_request)
    entry = run.log.entries[finished - 1]
    payload = entry.payload
    assert isinstance(payload, TurnFinishedPayload)
    run.log.entries[finished - 1] = entry.model_copy(
        update={"payload": payload.model_copy(update={"agent_messages": (QUESTION,)})}
    )


def test_a_talk_that_answers_with_a_question_keeps_the_result_and_the_review_asks_again() -> None:
    run = _talk_requested()
    _answered_only(run)

    view = fold_path(run.log.entries, OUTLINE, first_own_number=1)
    assert view.step_progress["annotate"].state is StepProgressState.DONE, "a talk owes no output"
    assert view.step_progress["review"].state is StepProgressState.DUE, "the review asks again"
    latest = view.outputs[("annotate", "result")]
    assert latest.structured == run.first_output.output, "on the result it had"

    renewed = run.log.human_step("review", reviews=run.first_output)
    request = run.log.entries[renewed - 1].payload
    assert isinstance(request, HumanStepRequestedPayload)
    assert with_talk(run.log.entries, request).answered_talk == AnsweredTalk(
        request=REQUEST, answer=QUESTION
    ), "the renewed review shows the person's request and the agent's question"
    assert reviewed_agent_turn(run.log.entries, request) == run.talk_request, (
        "the next talk continues the session the question was asked in"
    )
    talk = run.log.entries[run.talk_request - 1].payload
    assert isinstance(talk, TurnRequestedPayload)
    expected = talk.expected_output.model_copy(update={"kind": OutputKind.INSTANCE_DATA})
    started = talk_draft(run.log.entries, "annotate", expected, "the edited result", str(CONNECTOR))
    assert started is not None
    assert started.text == "the edited result", (
        "a finished talk left no unfinished draft: the next one starts from the review"
    )

    other = run.log.human_step("second_review", reviews=run.first_output)
    second = run.log.entries[other - 1].payload
    assert isinstance(second, HumanStepRequestedPayload)
    assert with_talk(run.log.entries, second).answered_talk is None, (
        "another review of the same result shows no talk it did not send"
    )


def test_a_step_turn_that_owes_its_output_still_fails_without_one() -> None:
    """The rule above is the talk's alone: the step's own turn must submit its result."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate", required=True))

    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    assert view.step_progress["annotate"].state is StepProgressState.FAILED


@dataclass(slots=True)
class _Results:
    """Module D's records, by result key, as far as the hand-off reads them."""

    records: dict[str, ExtractionRecord] = field(default_factory=dict)

    async def view(self, source: ResultReference) -> ExtractionRecord:
        record = self.records.get(str(source))
        if record is None:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, f"No fictional result {source}.")
        return record


@dataclass(frozen=True, slots=True)
class _Loaded:
    path: tuple[ThreadEntry, ...]
    thread: object


@dataclass(frozen=True, slots=True)
class _Runner:
    loaded: _Loaded

    async def load(self, _thread_id: ThreadId) -> _Loaded:
        return self.loaded


@dataclass(frozen=True, slots=True)
class _Context:
    runner: _Runner


@dataclass(frozen=True, slots=True)
class _Thread:
    project_id: str


@dataclass(frozen=True, slots=True)
class _Reads:
    path: tuple[ThreadEntry, ...]

    async def turn_provenance(self, turn_id: TurnId) -> TurnProvenance:
        request = next(
            entry
            for entry in self.path
            if isinstance(entry.payload, TurnRequestedPayload)
            and entry.payload.turn_id == str(turn_id)
        )
        return TurnProvenance(
            turn_id=str(turn_id),
            thread_id=request.thread_id,
            request=request,
            result=None,
            tool_calls=(),
            outputs=(),
            covered_message_authors=(),
            references_read=(),
            host=str(ThreadId.generate()).replace("thr_", "usr_"),
            connector_id=None,
        )


def _proposed(facts: ExtractionFacts) -> ExtractionRecord:
    return ExtractionRecord(
        facts=facts,
        state=CurationState.PROPOSED,
        digests=GraphDigests(
            mapping_version="1",
            assertion="sha256:" + "a" * 64,
            provenance="sha256:" + "a" * 64,
            quads=1,
        ),
        recorded_at=datetime(2026, 12, 2, tzinfo=UTC),
        decisions=(),
    )


@pytest.mark.xfail(
    strict=True,
    reason="M8 F2: an agent's result records no base (AgentGeneration has no field for it), "
    "so the fix needs a stored field: a store format decision, routed to the orchestrator",
)
@pytest.mark.asyncio
async def test_a_talks_corrected_result_continues_the_reviewed_results_lineage() -> None:
    run = _talk_requested()
    corrected = run.log.step_output(run.talk_turn, _instance_data())
    talk_finished = run.log.finished(run.talk_turn, run.talk_request, output_entry=corrected)
    first_finished = next(
        entry.number
        for entry in run.log.entries
        if isinstance(entry.payload, TurnFinishedPayload)
        and entry.payload.request_entry == run.first_request
    )
    path = tuple(run.log.entries)
    results = _Results()
    handoff = KnowledgeHandoff(
        cast("ServiceContext", _Context(_Runner(_Loaded(path, _Thread(str(ThreadId.generate())))))),
        cast("ThreadReads", _Reads(path)),
        cast("object", results),  # type: ignore[arg-type]
    )
    first = await handoff.facts_at(run.log.thread_id, first_finished)
    assert first is not None
    results.records[str(first.key)] = _proposed(first)
    talked = await handoff.facts_at(run.log.thread_id, talk_finished)
    assert talked is not None
    assert talked.key == ResultKey(run.log.thread_id, corrected, 0)

    assert lineage_of(talked) == lineage_of(first), "one lineage, so the individuals keep IRIs"
    closed = proposals_to_supersede(
        _proposed(talked), [results.records[str(first.key)], _proposed(talked)]
    )
    assert [proposal.record.facts.key for proposal in closed] == [first.key], (
        "accepting the correction closes the proposal it corrects"
    )
