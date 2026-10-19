"""Project content (module B). Spec: docs/components/content.md.

Owns everything versioned: corpus, ontology modules, shapes, competency questions, Workflow
and step definitions, prompts, label lists and examples; and the reviews, issues and
comments on them. Reads an item at a version, proposes change sets, diffs, runs checks
and the conflict check, and merges, sends back or scraps a change set.

Built in M1: Git-based versioned collections (one bare repository each), change sets
with all-or-nothing merges, and corpus import with user-defined segmentation.

Imports only the kernel. Other modules and the API use only what this package exports:
build the module with `build_content_module`, then call its services.
"""

from dmw.content.corpus.import_input import CorpusImportRecord, ImportMode
from dmw.content.corpus.import_planning import CorpusImportRequest
from dmw.content.model.change_sets import (
    CHANGE_SET_STATE_MACHINE,
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetMergeFacts,
    ChangeSetRecord,
    ChangeSetState,
)
from dmw.content.model.collections import (
    CollectionKind,
    CollectionRecord,
    CollectionVersion,
    CorpusImportResult,
)
from dmw.content.model.documents import (
    CorpusDocument,
    DocumentListing,
    DocumentListingEntry,
    DocumentVersion,
    Segment,
    SegmentVersion,
)
from dmw.content.model.segmentation import SEGMENTATION_FORMAT, SegmentationConfiguration, SplitRule
from dmw.content.services.change_sets import ChangeSetService
from dmw.content.services.collection_versions import CollectionVersionService, ItemChange
from dmw.content.services.corpora import CorpusOverview, CorpusService
from dmw.content.services.module import (
    ContentModule,
    build_content_module,
    build_content_module_from_parts,
)
from dmw.content.versioning.ports import (
    CommitDescription,
    FileChangeKind,
    RemoveFile,
    RepositoryPath,
    WriteFile,
)

__all__ = [
    "CHANGE_SET_STATE_MACHINE",
    "SEGMENTATION_FORMAT",
    "ChangeSetEvent",
    "ChangeSetHistoryEntry",
    "ChangeSetMergeFacts",
    "ChangeSetRecord",
    "ChangeSetService",
    "ChangeSetState",
    "CollectionKind",
    "CollectionRecord",
    "CollectionVersion",
    "CollectionVersionService",
    "CommitDescription",
    "ContentModule",
    "CorpusDocument",
    "CorpusImportRecord",
    "CorpusImportRequest",
    "CorpusImportResult",
    "CorpusOverview",
    "CorpusService",
    "DocumentListing",
    "DocumentListingEntry",
    "DocumentVersion",
    "FileChangeKind",
    "ImportMode",
    "ItemChange",
    "RemoveFile",
    "RepositoryPath",
    "Segment",
    "SegmentVersion",
    "SegmentationConfiguration",
    "SplitRule",
    "WriteFile",
    "build_content_module",
    "build_content_module_from_parts",
]
