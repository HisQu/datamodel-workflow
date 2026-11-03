"""Which content annotations a Thread proposes, from which entry and when (Q-43, W-11).

An agent step whose output contract says `destination: content_change_set` makes content
annotations: what a document contains. The Workflow decides which version of them is
proposed:

- No `review_output` step reviews the agent step's `result`: the agent's set, once its
  turn completes. The origin is the agent's `step_output` entry.
- A `review_output` step reviews it: the participant's confirmed or edited set, once they
  answer that step. The origin is the `human_input` entry; it answers the request whose
  reviewed input is the agent's output entry. Nothing is proposed when the turn completes.
- Reviews in a chain (each later one reviews the earlier one's `result`): the last one
  proposes (D22 (3)). Its request shows the earlier review's answer; the earlier answers
  propose nothing.
- A review whose request was superseded, because the agent step ran again while it waited:
  its answer proposes nothing; the review asked again for the new output does (RF-03).
- That review step is skipped ("review at the end" in batches): the set its request showed,
  once the skip is recorded: the agent's, with the agent's `step_output` entry as the
  origin, or in a chain an earlier review's answer, with that answer as the origin.

Annotations whose destination is `thread_log` stay in the Thread for a later step of the
Run, such as `builtin:save_annotations@1` (G2): nothing proposes them here, and like content
annotations they and their reviews are no knowledge data (`kept_from_knowledge_data`).

Pure functions over a Thread's path and its Workflow's outline; services build and propose
the artifact.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import AnnotationDestination, OutputPartName
from dmw.threads.domain.entries import (
    HumanInputPayload,
    HumanStepRequestedPayload,
)
from dmw.threads.domain.path_rules import superseded_requests
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.protocol.turns import TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.entries import EntryPayload, ThreadEntry
    from dmw.threads.domain.path_types import WorkflowOutline


@dataclass(frozen=True, slots=True)
class ContentAnnotations:
    """One annotation set due to be proposed to project content."""

    request: TurnRequestedPayload
    """The agent turn that made the set: its step and the versions it read."""
    annotations: AnnotationSet
    """The agent's set, or the participant's confirmed or edited one."""
    output_entry: int
    """The agent's final `step_output` entry."""
    origin_entry: int
    """The entry the proposal is saved from: the output entry, or the review answer."""


def completed_output(finished: TurnFinishedPayload) -> int | None:
    """The output entry of a completed turn, if it has one."""
    if finished.outcome is not TurnOutcome.COMPLETED:
        return None
    return finished.output_entry


def content_annotation_set(
    request: object, output: object
) -> tuple[TurnRequestedPayload, AnnotationSet] | None:
    """The request and annotation set of a turn whose output goes to project content, or
    `None`: the one rule for which outputs are content annotations."""
    if (
        isinstance(request, TurnRequestedPayload)
        and goes_to_content(request)
        and isinstance(output, StepOutputPayload)
        and isinstance(output.output, AnnotationSet)
    ):
        return request, output.output
    return None


def goes_to_content(request: object) -> bool:
    """Whether this is a turn request whose annotations are meant for project content."""
    return (
        isinstance(request, TurnRequestedPayload)
        and request.expected_output.destination is AnnotationDestination.CONTENT_CHANGE_SET
    )


_KEPT_FROM_KNOWLEDGE_DATA: Final = frozenset(
    {AnnotationDestination.CONTENT_CHANGE_SET, AnnotationDestination.THREAD_LOG}
)


def kept_from_knowledge_data(request: object) -> bool:
    """Whether this is a turn request whose annotations are no knowledge data (K-1): they are
    meant for project content (`goes_to_content`), or stay in the Thread log for a later
    step to save (G2)."""
    return (
        isinstance(request, TurnRequestedPayload)
        and request.expected_output.destination in _KEPT_FROM_KNOWLEDGE_DATA
    )


def may_settle(payload: EntryPayload) -> bool:
    """Whether an entry of this kind can make content annotations due: a completed turn
    with an output, an answer with an annotation set, or a skipped step. A completed
    turn's request must also go to content (`goes_to_content`)."""
    match payload:
        case TurnFinishedPayload() as finished:
            return completed_output(finished) is not None
        case HumanInputPayload(result=AnnotationSet()):
            return True
        case WorkflowEventPayload(event=WorkflowEventKind.SKIPPED):
            return True
        case _:
            return False


def due_at(
    path: Sequence[ThreadEntry], outline: WorkflowOutline | None, number: int
) -> ContentAnnotations | None:
    """The content annotations entry `number` makes due, or `None`."""
    index = next((at for at, entry in enumerate(path) if entry.number == number), None)
    if index is None:
        return None
    return _PathIndex(path, outline).due(index)


def all_due(
    path: Sequence[ThreadEntry], outline: WorkflowOutline | None
) -> list[ContentAnnotations]:
    """Every set the path made due, in log order."""
    indexed = _PathIndex(path, outline)
    found = (indexed.due(index) for index in range(len(path)))
    return [due for due in found if due is not None]


def reviews_annotations_kept_from_data(
    path: Sequence[ThreadEntry], request: HumanStepRequestedPayload
) -> bool:
    """Whether a human step reviews, directly or through earlier answers that reviewed it,
    an agent output that is no knowledge data (`kept_from_knowledge_data`). Its answer is
    then none either (knowledge-data.md K-1): it reaches content through a proposal, or
    through the step that saves it. Inputs shown as context play no part (Sol r2 S2)."""
    reviewed = _reviewed_entry(request)
    return reviewed is not None and _PathIndex(path, None).kept_from_data(reviewed)


def _reviewed_entry(request: HumanStepRequestedPayload) -> int | None:
    """The entry a `review_output` request shows for confirming or editing, whose output its
    answer is."""
    reviewed = request.reviewed_input() if request.response.get("kind") == "review_output" else None
    return None if reviewed is None else reviewed.from_entry


@final
class _PathIndex:
    """One path, its entries found by number and its finished turns by turn ID."""

    __slots__ = (
        "_by_number",
        "_finished",
        "_outline",
        "_path",
        "_requests",
        "_skips",
        "_superseded",
    )

    def __init__(self, path: Sequence[ThreadEntry], outline: WorkflowOutline | None) -> None:
        self._path = path
        self._outline = outline
        self._by_number = {entry.number: entry for entry in path}
        self._finished = {
            entry.payload.turn_id: entry.payload
            for entry in path
            if isinstance(entry.payload, TurnFinishedPayload)
        }
        self._requests = {
            entry.payload.turn_id: entry.payload
            for entry in path
            if isinstance(entry.payload, TurnRequestedPayload)
        }
        self._skips: dict[int, ContentAnnotations] | None = None
        """Path index of a skipped review → the agent's set it makes due; built once."""
        self._superseded = superseded_requests(path)

    def due(self, index: int) -> ContentAnnotations | None:
        entry = self._path[index]
        match entry.payload:
            case TurnFinishedPayload() as finished:
                made = self._made_by(finished)
                if made is None or self._reviewer(made.request) is not None:
                    return None
                return made
            case HumanInputPayload(answers_entry=answers):
                request = self._request(answers)
                carried = self._carried_by(entry.number)
                if (
                    request is None
                    or carried is None
                    or self._reviewer(carried.request) != request.step_key
                ):
                    return None
                return carried
            case WorkflowEventPayload(event=WorkflowEventKind.SKIPPED):
                if self._skips is None:
                    self._skips = self._skipped_reviews()
                return self._skips.get(index)
            case _:
                return None

    def reviewed(self, request: HumanStepRequestedPayload) -> ContentAnnotations | None:
        """The content annotations a review request shows (`_carried_by`)."""
        number = _reviewed_entry(request)
        return None if number is None else self._carried_by(number)

    def _carried_by(self, number: int) -> ContentAnnotations | None:
        """The content annotations entry `number` carries: an agent's final output its set;
        a review's answer the set it confirmed or edited, with the answer as the origin, so
        a chain of reviews carries the agent's set on (D22 (3)). `request` and
        `output_entry` always name the agent's turn and output."""
        entry = self._by_number.get(number)
        match entry.payload if entry is not None else None:
            case StepOutputPayload(turn_id=turn_id):
                finished = self._finished.get(turn_id)
                made = self._made_by(finished) if finished is not None else None
                return made if made is not None and made.output_entry == number else None
            case HumanInputPayload(result=AnnotationSet() as answered, answers_entry=answers):
                if answers in self._superseded:
                    return None
                earlier = self._request(answers)
                base = self.reviewed(earlier) if earlier is not None else None
                if base is None:
                    return None
                return replace(base, annotations=answered, origin_entry=number)
            case _:
                return None

    def kept_from_data(self, number: int) -> bool:
        """Whether the entry is an agent output that is no knowledge data, or an answer to
        a review of one. An answer only names earlier entries."""
        entry = self._by_number.get(number)
        match entry.payload if entry is not None else None:
            case StepOutputPayload(turn_id=turn_id):
                return kept_from_knowledge_data(self._requests.get(turn_id))
            case HumanInputPayload(answers_entry=answers):
                asked = self._request(answers)
                reviewed = None if asked is None else _reviewed_entry(asked)
                return reviewed is not None and reviewed < number and self.kept_from_data(reviewed)
            case _:
                return False

    def _skipped_reviews(self) -> dict[int, ContentAnnotations]:
        """Each skip of a proposing review step makes due the set it was to review: the
        one its withdrawn request showed, else (no request, or one showing no set) the
        latest: the agent step's, or an earlier review's answer in a chain. Not if an
        answer or an earlier skip settled that agent output already."""
        latest: dict[str, ContentAnnotations] = {}
        """Proposing reviewer key → the latest content annotations it would review."""
        shown: dict[str, ContentAnnotations | None] = {}
        """Reviewer key → what its unanswered request shows."""
        settled: set[int] = set()
        due: dict[int, ContentAnnotations] = {}
        for index, entry in enumerate(self._path):
            match entry.payload:
                case TurnFinishedPayload() as finished:
                    made = self._made_by(finished)
                    reviewer = self._reviewer(made.request) if made is not None else None
                    if made is not None and reviewer is not None:
                        latest[reviewer] = made
                case HumanStepRequestedPayload(step_key=key) as asked if key in latest:
                    shown[key] = self.reviewed(asked)
                case HumanInputPayload(answers_entry=answers) if answers not in self._superseded:
                    request = self._request(answers)
                    answered = shown.pop(request.step_key, None) if request is not None else None
                    carried = self._carried_by(entry.number)
                    last = self._reviewer(carried.request) if carried is not None else None
                    if answered is not None:
                        settled.add(answered.output_entry)
                    elif (
                        carried is not None
                        and last is not None
                        and request is not None
                        and last != request.step_key  # an earlier review of a chain
                    ):
                        latest[last] = carried
                case TurnRequestedPayload(supersedes=int() as withdrawn):
                    request = self._request(withdrawn)
                    if request is not None:
                        shown.pop(request.step_key, None)
                case WorkflowEventPayload(event=WorkflowEventKind.SKIPPED, step_key=str() as key):
                    target = shown.pop(key, None) or latest.get(key)
                    if target is not None and target.output_entry not in settled:
                        settled.add(target.output_entry)
                        due[index] = target
                case _:
                    pass
        return due

    def _made_by(self, finished: TurnFinishedPayload) -> ContentAnnotations | None:
        """The content annotations of a completed turn's final output, or `None`."""
        number = completed_output(finished)
        output = self._by_number.get(number) if number is not None else None
        request = self._by_number.get(finished.request_entry)
        if number is None or output is None or request is None:
            return None
        matched = content_annotation_set(request.payload, output.payload)
        if matched is None:
            return None
        return ContentAnnotations(
            request=matched[0], annotations=matched[1], output_entry=number, origin_entry=number
        )

    def _request(self, number: int) -> HumanStepRequestedPayload | None:
        entry = self._by_number.get(number)
        payload = entry.payload if entry is not None else None
        return payload if isinstance(payload, HumanStepRequestedPayload) else None

    def _reviewer(self, request: TurnRequestedPayload) -> str | None:
        """The key of the review step that proposes this agent step's result, if any: the
        last review of the chain over it (D22 (3))."""
        if self._outline is None or request.step_key is None:
            return None
        reviewer = self._outline.last_reviewer_of(request.step_key, OutputPartName.RESULT)
        return reviewer.key if reviewer is not None else None
