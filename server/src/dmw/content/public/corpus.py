"""Corpora: import input and requests, documents and segments, segmentation and source scopes
(public, Q-132)."""

from dmw.content.corpus.import_input import CorpusImportRecord, ImportMode
from dmw.content.corpus.import_planning import CorpusImportRequest
from dmw.content.corpus.input_segments import InputSegment
from dmw.content.corpus.seed_source import SeedSource, SourceFact
from dmw.content.corpus.segment_changes import (
    ChangeCounts,
    SegmentChangeKind,
    SegmentTextChange,
    TextReplacement,
    TextSnapshot,
)
from dmw.content.corpus.source_scopes import (
    CorpusScope,
    DocumentsScope,
    ExceptScope,
    IntersectionScope,
    ItemsScope,
    MetadataScope,
    ResolvedScope,
    ScopeUnit,
    SegmentRefsScope,
    SegmentsOf,
    SegmentsScope,
    SourceScope,
    TermsScope,
    UnionScope,
)
from dmw.content.domain.corpus_imports import (
    CORPUS_CURATION_KIND,
    CorpusImportProvenance,
    ImportedSourceFile,
    SourceVersionChange,
)
from dmw.content.domain.document_keys import KeyForm
from dmw.content.domain.documents import (
    AttachedListing,
    CorpusDocument,
    CorpusSearchHit,
    CorpusSearchResult,
    DocumentListing,
    DocumentListingEntry,
    DocumentVersion,
    Segment,
    SegmentVersion,
)
from dmw.content.domain.segmentation import (
    SEGMENTATION_FORMAT,
    SegmentationConfiguration,
    SegmentSource,
    SplitRule,
)
from dmw.content.search.attached import (
    AttachedChoices,
    AttachedData,
    AttachedFilter,
    AttachedKind,
    AttachedState,
    AttachedWith,
    DocumentAttachments,
    LabelRef,
    NothingAttached,
)
from dmw.content.search.ports import EntryOrder, SearchEngineDescription, SearchFeature

__all__ = [
    "CORPUS_CURATION_KIND",
    "SEGMENTATION_FORMAT",
    "AttachedChoices",
    "AttachedData",
    "AttachedFilter",
    "AttachedKind",
    "AttachedListing",
    "AttachedState",
    "AttachedWith",
    "ChangeCounts",
    "CorpusDocument",
    "CorpusImportProvenance",
    "CorpusImportRecord",
    "CorpusImportRequest",
    "CorpusScope",
    "CorpusSearchHit",
    "CorpusSearchResult",
    "DocumentAttachments",
    "DocumentListing",
    "DocumentListingEntry",
    "DocumentVersion",
    "DocumentsScope",
    "EntryOrder",
    "ExceptScope",
    "ImportMode",
    "ImportedSourceFile",
    "InputSegment",
    "IntersectionScope",
    "ItemsScope",
    "KeyForm",
    "LabelRef",
    "MetadataScope",
    "NothingAttached",
    "ResolvedScope",
    "ScopeUnit",
    "SearchEngineDescription",
    "SearchFeature",
    "SeedSource",
    "Segment",
    "SegmentChangeKind",
    "SegmentRefsScope",
    "SegmentSource",
    "SegmentTextChange",
    "SegmentVersion",
    "SegmentationConfiguration",
    "SegmentsOf",
    "SegmentsScope",
    "SourceFact",
    "SourceScope",
    "SourceVersionChange",
    "SplitRule",
    "TermsScope",
    "TextReplacement",
    "TextSnapshot",
    "UnionScope",
]
