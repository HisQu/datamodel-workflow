"""Import revision planning from exact records and observed corpus identities."""

from dataclasses import dataclass

from datamodel_workflow.core.text_references import document_reference
from ..heads import SourceHead, GenerationMember
from ..models import CorpusScope, RevisionCandidate, SourceRevision
from ..revision_encoding import corpus_identity_sha256
from .inputs import ParsedRecord


@dataclass(frozen=True)
class ImportRevisionContext:
    scope: CorpusScope
    source_key: str
    recipe_sha256: str


@dataclass(frozen=True)
class StagedImportReference:
    record: ParsedRecord
    revision: str
    base_revision: str | None
    expected_current_revision: str | None
    expected_source_key: str | None


def import_base_revision(
    source_key: str, head: SourceHead | None, member: GenerationMember | None
) -> str | None:
    if member and member.source_key == source_key and not member.removed:
        return member.revision
    if head and head.upstream_source_key == source_key:
        return head.upstream_revision
    return None


def _candidate(
    record: ParsedRecord,
    context: ImportRevisionContext,
    revision: str,
    base_revision: str | None,
    base: SourceRevision | None,
) -> RevisionCandidate:
    document = document_reference(
        project_id=context.scope.project_id,
        corpus_id=context.scope.corpus_id,
        document_id=record.document_id,
        revision=revision,
        text="\n".join(record.sections),
    )
    return RevisionCandidate(
        document_id=record.document_id,
        sections=record.sections,
        revision=revision,
        parent=base.document if base else None,
        author_id="import",
        reason="Imported source",
        origin="import",
        fingerprint=corpus_identity_sha256(
            (
                document.model_dump(),
                record.sections,
                base_revision,
                context.source_key,
                context.recipe_sha256,
            )
        ),
    )


def plan_import_record(
    record: ParsedRecord,
    context: ImportRevisionContext,
    *,
    head: SourceHead | None,
    member: GenerationMember | None,
    current: SourceRevision | None,
    base_revision: str | None,
    base: SourceRevision | None,
) -> tuple[StagedImportReference, RevisionCandidate | None]:
    """Reuse exact upstream text before adopting an identical unowned original.

    Base identity comes from the observation, independently of the loaded revision.
    The adapter verifies that every selected base exists before calling this planner.
    """
    revision = "import-" + corpus_identity_sha256(
        (
            context.scope.project_id,
            context.scope.corpus_id,
            context.source_key,
            record.document_id,
            base_revision,
            record.text_sha256,
            record.sections,
            context.recipe_sha256,
        )
    )
    if base and base.sections == record.sections and base_revision is not None:
        revision = base_revision
    elif (
        head
        and head.upstream_source_key is None
        and head.current_revision == head.original_revision
        and current
        and current.sections == record.sections
    ):
        revision = head.current_revision
    current_revision = current.document.revision if current else None
    staged = StagedImportReference(
        record,
        revision,
        base_revision,
        current_revision,
        member.source_key if member else head.upstream_source_key if head else None,
    )
    candidate = (
        _candidate(record, context, revision, base_revision, base)
        if revision != base_revision and revision != current_revision
        else None
    )
    return staged, candidate
