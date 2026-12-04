"""In-memory records of reviews (decisions, impact decisions, marks, requests and subjects), with
the same contracts as the MongoDB adapters; `InMemoryContentRecords` (in_memory_records.py)
holds them beside the other content records."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.impact.model import ImpactAcknowledgementRecord, ImpactRecord
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.reviews import (
        ReviewDecision,
        ReviewMark,
        ReviewRequest,
        ReviewRequestId,
        ReviewSubject,
    )
    from dmw.kernel.ids import ChangeSetId, ThreadId, UserId


class InMemoryReviewDecisionRecords:
    def __init__(self) -> None:
        self.decisions: list[ReviewDecision] = []

    async def insert(self, decision: ReviewDecision) -> None:
        if all(d.decision_id != decision.decision_id for d in self.decisions):
            self.decisions.append(decision)

    async def find_by_answer_key(
        self, change_set_id: ChangeSetId, answer_key: str
    ) -> ReviewDecision | None:
        return next(
            (
                d
                for d in self.decisions
                if d.change_set_id == change_set_id and d.answer_key == answer_key
            ),
            None,
        )

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewDecision]:
        return [decision for decision in self.decisions if decision.change_set_id == change_set_id]


class InMemoryImpactDecisionRecords:
    def __init__(self) -> None:
        self.decisions: list[ImpactRecord] = []

    async def insert(self, decision: ImpactRecord) -> None:
        def key(record: ImpactRecord) -> tuple[str, ...]:
            if isinstance(record, ImpactAcknowledgementRecord):
                return (str(record.change_set_id), "acknowledgement", str(record.head))
            return (
                str(record.change_set_id),
                "decision",
                record.module,
                record.kind,
                record.identifier,
            )

        if any(key(d) == key(decision) for d in self.decisions):
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "This impact decision is recorded.")
        self.decisions.append(decision)

    async def list_for(self, change_set_id: ChangeSetId) -> list[ImpactRecord]:
        return sorted(
            (d for d in self.decisions if d.change_set_id == change_set_id),
            key=lambda d: d.decided_at,
        )


class InMemoryReviewMarkRecords:
    def __init__(self) -> None:
        self.marks: dict[tuple[ChangeSetId, UserId, str], ReviewMark] = {}

    async def store(self, mark: ReviewMark) -> None:
        self.marks[mark.change_set_id, mark.reviewer, mark.unit_key] = mark

    async def find(
        self, change_set_id: ChangeSetId, reviewer: UserId, unit_key: str
    ) -> ReviewMark | None:
        return self.marks.get((change_set_id, reviewer, unit_key))

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewMark]:
        return sorted(
            (m for m in self.marks.values() if m.change_set_id == change_set_id),
            key=lambda m: m.at,
        )


class InMemoryReviewRequestRecords:
    def __init__(self) -> None:
        self.requests: dict[ReviewRequestId, ReviewRequest] = {}

    async def insert(self, request: ReviewRequest) -> None:
        if request.request_id in self.requests:
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "Taken.")
        self.requests[request.request_id] = request

    async def find(self, request_id: ReviewRequestId) -> ReviewRequest | None:
        return self.requests.get(request_id)

    async def list_for(self, change_set_id: ChangeSetId) -> list[ReviewRequest]:
        return sorted(
            (r for r in self.requests.values() if r.change_set_id == change_set_id),
            key=lambda r: r.at,
        )

    async def list_open_to(self, user: UserId, limit: int) -> list[ReviewRequest]:
        open_to = [r for r in self.requests.values() if r.asked == user and r.state == "open"]
        return sorted(open_to, key=lambda r: r.at, reverse=True)[:limit]

    async def replace(self, request: ReviewRequest) -> None:
        stored = self.requests.get(request.request_id)
        if stored is None or stored.revision != request.revision - 1:
            raise DmwError(ErrorCode.CONTENT_VERSION_CONFLICT, "Moved.")
        self.requests[request.request_id] = request


class InMemoryReviewSubjectRecords:
    def __init__(self) -> None:
        self.subjects: dict[ChangeSetId, ReviewSubject] = {}

    async def claim(self, subject: ReviewSubject) -> ReviewSubject:
        return self.subjects.setdefault(subject.change_set_id, subject)

    async def find(self, change_set_id: ChangeSetId) -> ReviewSubject | None:
        return self.subjects.get(change_set_id)

    async def list_of_threads(self, thread_ids: Sequence[ThreadId]) -> list[ReviewSubject]:
        return [subject for subject in self.subjects.values() if subject.thread_id in thread_ids]
