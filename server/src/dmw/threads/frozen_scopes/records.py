"""Freezing derived records for a tool input (`derived_records@1`): which documents, which
item reads which document, and which complete set the bytes come from. The bytes stay in
module B; the manifest names each record by the SHA-256 of its base64 text, so a record that
changed after freezing fails the read instead of being swapped."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from dmw.content.public.corpus import DocumentVersion
from dmw.content.public.process import ANNOTATION_SET_SCHEMA, ArtifactContent
from dmw.content.public.project import FewShotExampleVersion, ProcessItemVersion
from dmw.content.public.services import open_definition_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SegmentRef, VersionRef
from dmw.threads.frozen_scopes.models import (
    DerivedRecordsScope,
    LeftOutCandidate,
    RecordedCandidate,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content import ContentModule
    from dmw.content.public.corpus import RecordSet
    from dmw.content.public.project import ProjectItemVersion
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads.frozen_scopes.manifests import ManifestBuilder


async def freeze_record_units(  # noqa: PLR0913 - the content, the set, then the documents
    content: ContentModule,
    manifest: ManifestBuilder,
    table: str,
    *,
    asked_for: ProjectId | None,
    record_kind: str,
    corpus_version: CollectionVersionRef,
    items: Sequence[str],
    subject: VersionRef | None,
) -> DerivedRecordsScope:
    """Add one `record` unit per document the subject and `items` read to `table`, and say
    which item reads which; with no complete set, add none and say so. Each of `items`
    is read as one of the project `asked_for` (`ProjectReads.item_or_document`); with none, where
    the step's own selector gave them, as a run resolves its definition (PG-5)."""
    open_named = (
        partial(open_definition_reference, content)
        if asked_for is None
        else content.reads_for(asked_for).item_or_document
    )
    record_set = await content.corpora.derived_records.complete_set(corpus_version, record_kind)
    in_version = {
        reference.item_id: reference
        for reference in await content.corpora.document_references(corpus_version)
    }
    subject_document = in_version.get(subject.item_id) if subject is not None else None
    candidates: list[RecordedCandidate] = []
    left_out: list[LeftOutCandidate] = []
    for item in dict.fromkeys(items):
        document = await item_document(open_named, item)
        current = in_version.get(document.item_id) if document is not None else None
        if document is None:
            left_out.append(LeftOutCandidate(item=item, reason="no_document"))
        elif current is None:
            left_out.append(LeftOutCandidate(item=item, reason="not_in_corpus"))
        elif current == subject_document:
            left_out.append(LeftOutCandidate(item=item, reason="same_document"))
        else:
            candidates.append(RecordedCandidate(item=item, document=str(current)))
    if record_set is None:
        return _scope(record_kind, None, subject_document, candidates, left_out)
    frozen = {candidate.document for candidate in candidates}
    if subject_document is not None:
        frozen.add(str(subject_document))
    for reference in sorted(frozen):
        record = await content.corpora.derived_records.read(record_set, VersionRef.parse(reference))
        manifest.add(table, reference, "record", record.text())
    return _scope(record_kind, record_set, subject_document, candidates, left_out)


async def record_text(content: ContentModule, scope: DerivedRecordsScope, document: str) -> str:
    """A frozen record's text again: its bytes in base64, of the identity the scope names."""
    if scope.identity_digest is None:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID, "Frozen derived records name no complete set."
        )
    record = await content.corpora.derived_records.read_record(
        scope.record_kind, scope.identity_digest, VersionRef.parse(document)
    )
    return record.text()


async def item_document(
    open_named: Callable[[VersionRef], Awaitable[ProjectItemVersion | DocumentVersion]], item: str
) -> VersionRef | None:
    """The document version an item comes from: a segment's document, a document itself, a
    few-shot example's source or an annotation set's document; `None` if it names none."""
    if "#" in item:
        return SegmentRef.parse(item).document
    opened = await open_named(VersionRef.parse(item))
    if isinstance(opened, DocumentVersion):
        return opened.reference
    if isinstance(opened, FewShotExampleVersion):
        source = opened.content.source
        if source is None:
            return None
        return SegmentRef.parse(source).document if "#" in source else VersionRef.parse(source)
    artifact = opened.content if isinstance(opened, ProcessItemVersion) else None
    if isinstance(artifact, ArtifactContent) and artifact.schema_name == ANNOTATION_SET_SCHEMA:
        document = artifact.content.get("document") if isinstance(artifact.content, dict) else None
        if isinstance(document, str):
            return VersionRef.parse(document)
    return None


def _scope(
    record_kind: str,
    record_set: RecordSet | None,
    subject: VersionRef | None,
    candidates: list[RecordedCandidate],
    left_out: list[LeftOutCandidate],
) -> DerivedRecordsScope:
    return DerivedRecordsScope(
        record_kind=record_kind,
        status="complete" if record_set is not None else "none",
        identity_digest=record_set.identity_digest if record_set is not None else None,
        identity=record_set.identity if record_set is not None else None,
        published_by=record_set.published_by if record_set is not None else None,
        subject=str(subject) if subject is not None else None,
        candidates=tuple(candidates),
        left_out=tuple(left_out),
    )
