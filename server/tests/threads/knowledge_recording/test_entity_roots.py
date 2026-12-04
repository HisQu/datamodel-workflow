"""K-9/K-11: a reviewed ABox keeps the individuals of its lineage's first result."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest

from dmw.data import ResultKey
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, ThreadEntryRef, VersionRef
from dmw.threads.domain.turn_entries import InstanceDataSet
from dmw.threads.knowledge_recording import service
from dmw.threads.knowledge_recording.facts import HumanOutput
from dmw.threads.knowledge_recording.service import KnowledgeHandoff
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data import (
        AcceptanceSubject,
        BulkMark,
        CurationDecisionKind,
        DecidedExtraction,
        ExtractionFacts,
        ExtractionRecord,
        RecordedExtraction,
        ResultReference,
    )
    from dmw.kernel.checks import ReasoningProfile
    from dmw.kernel.ids import ThreadId, UserId
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_reads.reads import ThreadReads


class _UnrecordedResults:
    async def record(self, facts: ExtractionFacts) -> RecordedExtraction:
        raise NotImplementedError

    async def view(self, source: ResultReference) -> ExtractionRecord:
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, f"No fictional result {source}.")

    async def lineage(self, source: ResultReference) -> list[ExtractionRecord]:
        raise NotImplementedError

    async def claim_acceptance(
        self, source: ResultReference, *, thread_id: ThreadId, step_key: str
    ) -> AcceptanceSubject:
        raise NotImplementedError

    async def require_checks_pass(
        self,
        sources: Sequence[ResultReference],
        *,
        answer_key: str | None = None,
        reasoning_profile: ReasoningProfile | None = None,
    ) -> None:
        raise NotImplementedError

    async def decide(
        self,
        source: ResultReference,
        *,
        kind: CurationDecisionKind,
        comment: str,
        curator: UserId,
        answer_key: str | None = None,
        bulk: BulkMark | None = None,
    ) -> DecidedExtraction:
        raise NotImplementedError


@pytest.mark.asyncio
async def test_an_unrecorded_carried_revision_roots_at_its_output_entry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Spec K-9: `entity_root` names an output entry; a revision key is not one.
    log = LogBuilder().started(workflow=False)
    request = log.human_step("review")
    answer = log.answered(request)
    revision = ResultKey(log.thread_id, request, 1)
    monkeypatch.setattr(service, "reviewed_output_of", lambda _output, _path: str(revision))
    handoff = KnowledgeHandoff(
        cast("ServiceContext", None), cast("ThreadReads", None), _UnrecordedResults()
    )
    output = HumanOutput(
        entry=log.entries[answer - 1],
        request=log.entries[request - 1],
        annotations=InstanceDataSet(
            output_kind="instance_data",
            document=str(VersionRef(ItemId.generate(), GitObjectId("1" * 40))),
            model=str(CollectionVersionRef(CollectionId.generate(), GitObjectId("2" * 40))),
            statements=(),
        ),
    )
    root = await handoff._entity_root(output, log.entries)  # noqa: SLF001 - the rule under test
    assert root == str(ThreadEntryRef(log.thread_id, request))
