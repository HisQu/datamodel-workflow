"""Resolve evidence within the frozen selected entries (W-15 S-3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentPath, SegmentRef, VersionRef
from dmw.threads.services.output_checks.span_anchoring import AnchoredSpan, anchor_span

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.corpus import CorpusDocument
    from dmw.threads.domain.turn_entries import VersionsUsed


@dataclass(frozen=True, slots=True)
class SelectionAnchors:
    default: VersionRef
    documents: dict[VersionRef, CorpusDocument]
    selection: tuple[str, ...]
    scope: SegmentRef | None

    def anchor(
        self, *, document: str | None, segment_path: str, quote: str, occurrence: int
    ) -> AnchoredSpan | str:
        try:
            reference = VersionRef.parse(document) if document is not None else self.default
            path = SegmentPath.parse(segment_path)
        except DmwError:
            return "The document reference or segment path is invalid."
        if self.selection:
            permitted = False
            for entry in self.selection:
                segment = SegmentRef.parse(entry) if "#" in entry else None
                selected_document = segment.document if segment else VersionRef.parse(entry)
                if reference == selected_document and (
                    segment is None
                    or path.steps[: len(segment.segment_path.steps)] == segment.segment_path.steps
                ):
                    permitted = True
                    break
            if not permitted:
                return "The anchor is outside the selected entries."
        source = self.documents.get(reference)
        if source is None:
            return "The anchor names a document outside the allowed sources."
        return anchor_span(
            source,
            reference,
            segment_path=segment_path,
            quote=quote,
            occurrence=occurrence,
            scope=None if self.selection else self.scope,
        )


async def selection_anchors(
    content: ContentModule, versions: VersionsUsed, default: VersionRef
) -> SelectionAnchors:
    references = {
        SegmentRef.parse(entry).document if "#" in entry else VersionRef.parse(entry)
        for entry in versions.selection
    }
    if not references:
        references.add(default)
    documents = {
        reference: (await content.corpora.open_document(reference)).document
        for reference in references
    }
    return SelectionAnchors(default, documents, versions.selection, subject_scope(versions))


def anchored_documents(segments: list[str], navigation: str) -> tuple[str, ...]:
    documents = tuple(sorted({str(SegmentRef.parse(segment).document) for segment in segments}))
    return () if documents == (navigation,) or not documents else documents


def subject_scope(versions: VersionsUsed) -> SegmentRef | None:
    subject = versions.subject
    if versions.selection or subject is None or "#" not in subject:
        return None
    return SegmentRef.parse(subject)
