"""Module D's extraction results for module C's tests (K-2). Fictional facts only."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.data import (
    AcceptanceSubject,
    AcceptedInstanceData,
    CurationDecisionKind,
    CurationState,
    DecidedExtraction,
    ExtractionRecord,
    GraphDigests,
    RecordedExtraction,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.data import ExtractionFacts, ResultReference
    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.kernel.refs import VersionRef


@dataclass
class FakeKnowledgeIntake:
    """Module D's extraction results: notes the facts module C hands over (K-2)."""

    recorded: list[ExtractionFacts] = field(default_factory=list)
    accepted: AcceptedInstanceData = field(
        default_factory=lambda: AcceptedInstanceData(results=(), n_triples="")
    )
    """What `accepted_instance_data` answers, for every project."""
    asked_documents: list[VersionRef | None] = field(default_factory=list)
    """The document version each `accepted_instance_data` call named, `None` for a project."""
    subjects: dict[str, AcceptanceSubject] = field(default_factory=dict)
    """Each result's acceptance step, by result key, once claimed."""
    decided: dict[str, tuple[CurationDecisionKind, str, str]] = field(default_factory=dict)
    """Each result's decision: its kind, curator and answer key."""

    async def record(self, facts: ExtractionFacts) -> RecordedExtraction:
        self.recorded.append(facts)
        return RecordedExtraction(record=_proposed(facts), created=True)

    async def view(self, source: ResultReference) -> ExtractionRecord:
        for facts in self.recorded:
            if str(facts.key) == str(source):
                decided = self.decided.get(str(source))
                state = (
                    CurationState.PROPOSED
                    if decided is None
                    else CurationState.ACCEPTED
                    if decided[0] is CurationDecisionKind.ACCEPT
                    else CurationState.REJECTED
                )
                return _proposed(facts).model_copy(
                    update={"state": state, "acceptance_subject": self.subjects.get(str(source))}
                )
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No extraction result.",
            details={"resource_kind": "extraction"},
        )

    async def claim_acceptance(
        self, source: ResultReference, *, thread_id: ThreadId, step_key: str
    ) -> AcceptanceSubject:
        await self.view(source)
        return self.subjects.setdefault(
            str(source),
            AcceptanceSubject(
                thread_id=str(thread_id), step_key=step_key, claimed_at=datetime.now(UTC)
            ),
        )

    async def decide(
        self,
        source: ResultReference,
        *,
        kind: CurationDecisionKind,
        comment: str,
        curator: UserId,
        answer_key: str | None = None,
    ) -> DecidedExtraction:
        del comment
        earlier = self.decided.get(str(source))
        if earlier is None or earlier[2] != answer_key:
            if earlier is not None:
                raise DmwError(ErrorCode.ILLEGAL_STATE_TRANSITION, "Decided before.")
            self.decided[str(source)] = (kind, str(curator), answer_key or "")
        return DecidedExtraction(await self.view(source))

    async def accepted_instance_data(
        self, project_id: ProjectId, document: VersionRef | None = None
    ) -> AcceptedInstanceData:
        del project_id
        self.asked_documents.append(document)
        return self.accepted


def _proposed(facts: ExtractionFacts) -> ExtractionRecord:
    return ExtractionRecord(
        facts=facts,
        state=CurationState.PROPOSED,
        digests=GraphDigests(
            mapping_version="dmw-provenance@1",
            assertion="sha256:" + "0" * 64,
            provenance="sha256:" + "0" * 64,
            quads=0,
        ),
        recorded_at=facts.recorded_at,
        decisions=(),
    )
