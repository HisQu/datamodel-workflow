"""Request and response bodies of the content routes.

References travel in their canonical text forms (`docs/components/content.md` D-2), so
clients can store and compare them as strings.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field, Json

from dmw.api.routes.content.attached_bodies import AttachedFormBody, attached_forms
from dmw.content.public.corpus import CorpusImportRecord, ImportMode, SegmentationConfiguration

if TYPE_CHECKING:
    from dmw.content.public.corpus import AttachedListing, DocumentVersion, Segment, SegmentVersion
    from dmw.content.public.services import CorpusOverview, LatestDocumentVersion
    from dmw.content.public.versioning import CollectionVersion, CorpusImportResult
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import SegmentStep


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CorpusCreationBody(_Body):
    name: str = Field(min_length=1, max_length=200)
    segmentation: SegmentationConfiguration


class CorpusImportBody(_Body):
    mode: ImportMode
    expected_version: str | None = Field(
        description="Commit ID of the corpus version this import was prepared for; null for "
        "the latest. A newer version makes the import fail with content_version_conflict."
    )
    segmentation: SegmentationConfiguration | None = Field(
        description="A new segmentation configuration, or null to keep the current one."
    )
    documents: list[CorpusImportRecord]


class JsonLinesImportQuery(_Body):
    """The query parameters of a JSON Lines import; the documents are the request body."""

    mode: ImportMode
    expected_version: str | None = Field(
        default=None,
        description="Commit ID of the corpus version this import was prepared for; omit it "
        "for the latest. A newer version makes the import fail with content_version_conflict.",
    )
    segmentation: Json[SegmentationConfiguration] | None = Field(
        default=None,
        description="A new segmentation configuration as JSON text, applied in the same new "
        "corpus version as the documents; omit it to keep the current one.",
    )
    proposal_title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Propose the import as a corpus change set with this title instead, "
        "planned on the latest version, for the corpus's curators to merge or scrap: "
        "`propose_change` is enough. Omit it to import directly.",
    )
    client_key: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="With `proposal_title`: a key naming this exact proposal. A call repeating "
        "it returns the change set it opened, in whatever state, never a second one.",
    )


class CorpusImportRoute(StrEnum):
    """How the caller's import into a corpus is written (Q-30): `direct` into a corpus
    without documents or by its curator, else as a `proposal` its curators decide."""

    DIRECT = "direct"
    PROPOSAL = "proposal"


class CorpusImportRouteBody(_Body):
    route: CorpusImportRoute


class CorpusImportProposalBody(_Body):
    proposed_change_set_id: str | None = Field(
        description="The corpus change set holding the import; null if it would change nothing."
    )


class CorpusBody(_Body):
    corpus_id: str
    project_id: str
    name: str
    created_by: str
    created_at: datetime
    latest_version: str = Field(description="Collection version reference: <corpus id>@<commit>.")
    segmentation: SegmentationConfiguration = Field(
        description="The segmentation configuration of `latest_version`."
    )
    segment_types: list[str] = Field(
        description="The kinds of segment below the document that its rules make, by depth: "
        "what a search can be limited to (`segment_type`)."
    )
    unit_types: list[str] = Field(
        description="The kinds of segment that repeat below the document, by depth: what a "
        "search hit can be instead of the whole document (`unit`), with the segment that "
        "leads them as context."
    )

    @classmethod
    def of(cls, overview: CorpusOverview) -> Self:
        record = overview.record
        return cls(
            corpus_id=str(record.collection_id),
            project_id=str(record.project_id),
            name=record.name,
            created_by=str(record.created_by),
            created_at=record.created_at,
            latest_version=str(overview.latest_version),
            segmentation=overview.segmentation,
            segment_types=list(overview.segmentation.segment_types_below_document),
            unit_types=list(overview.segmentation.unit_segment_types),
        )


class CollectionVersionBody(_Body):
    """One version of a collection: a corpus version or a model version."""

    reference: str
    commit: str
    parents: list[str]
    message: str
    author: str | None = Field(description="User ID of the author; null for the server.")
    committed_at: datetime

    @classmethod
    def of(cls, version: CollectionVersion) -> Self:
        return cls(
            reference=str(version.reference),
            commit=str(version.reference.commit),
            parents=[str(parent) for parent in version.parents],
            message=version.message,
            author=str(version.author) if version.author is not None else None,
            committed_at=version.committed_at,
        )


class CorpusVersionBody(CollectionVersionBody):
    """A corpus version (its own name in the API schema)."""


class CorpusImportResultBody(_Body):
    version: str
    created_version: bool = Field(description="False if nothing changed; `version` is current.")
    added_item_ids: list[str]
    modified_item_ids: list[str]
    removed_item_ids: list[str]
    unchanged_item_ids: list[str]
    segmentation_changed: bool

    @classmethod
    def of(cls, result: CorpusImportResult) -> Self:
        return cls(
            version=str(result.version),
            created_version=result.created_version,
            added_item_ids=[str(item_id) for item_id in result.added_item_ids],
            modified_item_ids=[str(item_id) for item_id in result.modified_item_ids],
            removed_item_ids=[str(item_id) for item_id in result.removed_item_ids],
            unchanged_item_ids=[str(item_id) for item_id in result.unchanged_item_ids],
            segmentation_changed=result.segmentation_changed,
        )


class DocumentListingEntryBody(_Body):
    key: str
    short_key: str | None = Field(
        description="The key as the corpus version's first key form writes it short, such as "
        "`3/58` for `10300058` (`key_forms`); null if no form writes it."
    )
    reference: str
    attached: list[AttachedFormBody] = Field(
        description="Data attached to the document, the most developed first; empty if raw."
    )


class DocumentListingBody(_Body):
    corpus_version: str
    total_document_count: int
    documents: list[DocumentListingEntryBody]

    @classmethod
    def of(cls, attached: AttachedListing) -> Self:
        listing = attached.listing
        return cls(
            corpus_version=str(listing.corpus_version),
            total_document_count=listing.total_document_count,
            documents=[
                DocumentListingEntryBody(
                    key=entry.key,
                    short_key=entry.short_key,
                    reference=str(entry.reference),
                    attached=attached_forms(attached.attachments.get(entry.reference.item_id)),
                )
                for entry in listing.documents
            ],
        )


class LatestDocumentVersionBody(_Body):
    reference: str = Field(description="Document version reference: <item id>@<blob id>.")
    corpus_version: str = Field(
        description="The corpus's latest version, which holds this document version."
    )

    @classmethod
    def of(cls, latest: LatestDocumentVersion) -> Self:
        return cls(reference=str(latest.reference), corpus_version=str(latest.corpus_version))


class SegmentBody(_Body):
    segment_type: str
    ordinal: int | None
    path: str = Field(description="Segment path from the document down; empty for the document.")
    start: int = Field(description="Start offset in Unicode code points, inclusive.")
    end: int = Field(description="End offset in Unicode code points, exclusive.")
    context: str | None = Field(
        default=None,
        description="For a hit unit, the path of the sibling that leads it, as a register's "
        "head leads each subentry: a search hit shows it beside the unit, and a Run started on "
        "the unit reads it too (#218, #104). `null` for any other segment.",
    )
    children: list[SegmentBody]

    @classmethod
    def of(
        cls,
        segment: Segment,
        *,
        parent_steps: tuple[SegmentStep, ...] | None,
        leading: Segment | None = None,
    ) -> Self:
        steps = () if parent_steps is None else (*parent_steps, segment.step)
        leads = {child.step: lead for child, lead in segment.units()}
        return cls(
            segment_type=segment.segment_type,
            ordinal=segment.ordinal,
            path=_path(steps),
            start=segment.start,
            end=segment.end,
            context=None if leading is None else _path((*steps[:-1], leading.step)),
            children=[
                cls.of(child, parent_steps=steps, leading=leads.get(child.step))
                for child in segment.children
            ],
        )


def _path(steps: tuple[SegmentStep, ...]) -> str:
    return "/".join(str(step) for step in steps)


class DocumentBody(_Body):
    reference: str
    item_id: str
    corpus_id: str = Field(
        description="The corpus that holds the document: a start on it binds a version of this "
        "corpus (BA16-07)."
    )
    key: str
    metadata: dict[str, str]
    text: str
    segments: SegmentBody

    @classmethod
    def of(cls, document_version: DocumentVersion, corpus_id: CollectionId) -> Self:
        document = document_version.document
        return cls(
            reference=str(document_version.reference),
            item_id=str(document.item_id),
            corpus_id=str(corpus_id),
            key=document.key,
            metadata=dict(document.metadata),
            text=document.text,
            segments=SegmentBody.of(document.root_segment, parent_steps=None),
        )


class SegmentVersionBody(_Body):
    reference: str
    segment_type: str
    ordinal: int | None
    start: int
    end: int
    text: str

    @classmethod
    def of(cls, segment_version: SegmentVersion) -> Self:
        segment = segment_version.segment
        return cls(
            reference=str(segment_version.reference),
            segment_type=segment.segment_type,
            ordinal=segment.ordinal,
            start=segment.start,
            end=segment.end,
            text=segment_version.text,
        )
