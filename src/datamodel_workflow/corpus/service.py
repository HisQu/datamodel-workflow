"""Source reads and corrections over one revision authority and optional seed adapter."""

from __future__ import annotations

from datamodel_workflow.core.errors import ResourceNotFound

from collections.abc import Callable, Sequence
from difflib import unified_diff

from .sources import (
    CorpusSource,
    SourceRecord,
    literal_document_id,
    load_current_documents,
)
from .config import CorpusSearchPolicy
from .derivatives import ReviewedDerivative, SegmentationProposal, segment_lines
from .models import CorpusScope, SourceConflict, SourceRevision
from .ports import SourceRevisions
from .search import CurrentCorpusSearch, CurrentSearchPage
import contextlib


class CorpusService[Revisions: SourceRevisions]:
    def __init__(
        self,
        repository: Revisions,
        scope: CorpusScope,
        fallback: CorpusSource | None = None,
        *,
        search: CurrentCorpusSearch,
        normalize_document_id: Callable[[str], str] = literal_document_id,
    ) -> None:
        self.repository, self.scope, self.fallback = repository, scope, fallback
        self.normalize_document_id = normalize_document_id
        self.search = search

    def lookup_document_id(self, document_id: str) -> str:
        return self.normalize_document_id(document_id)

    async def search_current(
        self,
        query: str,
        *,
        limit: int,
        policy: CorpusSearchPolicy,
    ) -> CurrentSearchPage:
        """Search only this service's corpus, without implicitly seeding missing rows."""
        return await self.search(self.scope, query, limit=limit, policy=policy)

    async def read_current_many(
        self,
        document_ids: Sequence[str],
    ) -> dict[str, SourceRecord]:
        """Managed revisions win; never refresh them implicitly from upstream."""
        stored = await self.repository.current_many(self.scope, document_ids)
        missing = [
            identifier for identifier in document_ids if identifier not in stored
        ]
        if missing:
            removed = await self.repository.generations.removed_ids(
                self.scope, tuple(missing)
            )
            missing = [
                identifier for identifier in missing if identifier not in removed
            ]
        if missing and self.fallback is not None:
            found = await load_current_documents(
                self.fallback,
                missing,
                project_id=self.scope.project_id,
                corpus_id=self.scope.corpus_id,
                max_characters=self.repository.max_characters,
            )
            for identifier, (reference, sections) in found.items():
                await self.repository.bootstrap(
                    self.scope,
                    SourceRecord(identifier, reference.revision, sections),
                )
            # An import may have committed during seed capture. Read the whole
            # requested set again so old heads cannot mix with newly imported ones.
            stored = await self.repository.current_many(self.scope, document_ids)
        return {
            identifier: SourceRecord(identifier, row.document.revision, row.sections)
            for identifier, row in stored.items()
        }

    async def current(self, document_id: str) -> SourceRevision:
        current = await self.repository.current(self.scope, document_id)
        if current is not None:
            return current
        found = await self.read_current_many((document_id,))
        if document_id in found:
            current = await self.repository.current(self.scope, document_id)
            if current is not None:
                return current
        raise ResourceNotFound("source document not found")

    async def preview(
        self,
        document_id: str,
        expected_revision: str | None,
        sections: Sequence[str],
    ) -> tuple[SourceRevision | None, str]:
        parts = self.repository.validate_sections(sections)
        try:
            current = await self.current(document_id)
        except ResourceNotFound:
            current = None
        if (current.document.revision if current else None) != expected_revision:
            raise SourceConflict(
                "source changed since editing began",
                current.document if current else None,
            )
        old_sections = current.sections if current else ()
        old_lines = "\n".join(old_sections).splitlines(keepends=True)
        new_lines = "\n".join(parts).splitlines(keepends=True)
        # Bound diff comparison on unusually line-dense inputs by falling back
        # to the already bounded sections. Saved source bytes remain exact.
        if len(old_lines) + len(new_lines) > 4000:
            old_lines = [part + "\n" for part in old_sections]
            new_lines = [part + "\n" for part in parts]
        # Preview has no persistence authority; save repeats the revision check.
        lines = unified_diff(
            old_lines,
            new_lines,
            fromfile="current source",
            tofile="proposed source",
        )
        # Without a terminal LF, difflib otherwise concatenates removed and
        # added text. The marker is display-only; revisions retain exact bytes.
        diff = "".join(
            line if line.endswith("\n") else line + "\n\\ No newline at end of source\n"
            for line in lines
        )
        return current, diff

    async def save(
        self,
        document_id: str,
        *,
        sections: Sequence[str],
        expected_revision: str | None,
        operation_id: str,
        author_id: str,
        reason: str,
    ) -> SourceRevision:
        # Preserve the exact seed before first correction. Explicit new records
        # also check an existing upstream ID instead of shadowing it silently.
        with contextlib.suppress(ResourceNotFound):
            await self.current(document_id)
        return await self.repository.save(
            self.scope,
            document_id,
            sections=sections,
            expected_revision=expected_revision,
            operation_id=operation_id,
            author_id=author_id,
            reason=reason,
        )

    async def preview_derivative(
        self,
        document_id: str,
        expected_revision: str,
        name: str,
    ) -> tuple[SegmentationProposal, SourceRevision]:
        current = await self.current(document_id)
        if current.document.revision != expected_revision:
            raise SourceConflict(
                "source changed since derivative preview", current.document
            )
        return segment_lines(
            current, name, max_segments=self.repository.max_sections
        ), current

    async def save_derivative(
        self,
        document_id: str,
        expected_revision: str,
        name: str,
        *,
        author_id: str,
        reason: str,
    ) -> ReviewedDerivative:
        # A lost response can be replayed after the source moves. Resolve the
        # exact pinned parent first; the store returns an existing review before
        # its transaction checks whether a new review still has current input.
        await self.current(document_id)
        source = await self.repository.read_revision(
            self.scope, document_id, expected_revision
        )
        if source is None or not await self.repository.is_activated(
            self.scope, document_id, expected_revision
        ):
            raise ResourceNotFound("derivative parent source revision not found")
        proposal = segment_lines(
            source, name, max_segments=self.repository.max_sections
        )
        return await self.repository.derivatives.save(
            self.scope,
            proposal,
            reviewed_by=author_id,
            review_reason=reason,
        )
