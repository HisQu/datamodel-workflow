"""Source revision capabilities consumed by the corpus service."""

from collections.abc import Sequence
from typing import Protocol

from .derivatives import ReviewedDerivative, SegmentationProposal
from .models import CorpusScope, SourceRevision
from .sources import SourceRecord


class GenerationRemovals(Protocol):
    async def removed_ids(
        self, scope: CorpusScope, ids: tuple[str, ...]
    ) -> set[str]: ...


class DerivativeReviews(Protocol):
    async def save(
        self,
        scope: CorpusScope,
        proposal: SegmentationProposal,
        *,
        reviewed_by: str,
        review_reason: str,
    ) -> ReviewedDerivative: ...


class SourceRevisions(Protocol):
    @property
    def max_characters(self) -> int: ...

    @property
    def max_sections(self) -> int: ...

    @property
    def generations(self) -> GenerationRemovals: ...

    @property
    def derivatives(self) -> DerivativeReviews: ...

    def validate_sections(self, sections: Sequence[str]) -> tuple[str, ...]: ...

    async def bootstrap(
        self, scope: CorpusScope, record: SourceRecord
    ) -> SourceRevision: ...

    async def current(
        self, scope: CorpusScope, document_id: str
    ) -> SourceRevision | None: ...

    async def current_many(
        self, scope: CorpusScope, ids: Sequence[str]
    ) -> dict[str, SourceRevision]: ...

    async def save(
        self,
        scope: CorpusScope,
        document_id: str,
        *,
        sections: Sequence[str],
        expected_revision: str | None,
        operation_id: str,
        author_id: str,
        reason: str,
    ) -> SourceRevision: ...

    async def read_revision(
        self, scope: CorpusScope, document_id: str, revision: str
    ) -> SourceRevision | None: ...

    async def is_activated(
        self, scope: CorpusScope, document_id: str, revision: str
    ) -> bool: ...
