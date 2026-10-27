"""Module D's extraction results for module C's tests (K-2). Fictional facts only."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.data import CurationState, ExtractionRecord, GraphDigests, RecordedExtraction
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.data import ExtractionFacts, ResultReference


@dataclass
class FakeKnowledgeIntake:
    """Module D's extraction results: notes the facts module C hands over (K-2)."""

    recorded: list[ExtractionFacts] = field(default_factory=list)

    async def record(self, facts: ExtractionFacts) -> RecordedExtraction:
        self.recorded.append(facts)
        return RecordedExtraction(
            record=ExtractionRecord(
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
            ),
            created=True,
        )

    async def view(self, source: ResultReference) -> ExtractionRecord:
        for facts in self.recorded:
            if str(facts.key) == str(source):
                return (await self.record(facts)).record
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No extraction result.",
            details={"resource_kind": "extraction"},
        )
