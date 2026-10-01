"""Owner-visible import reviews and observed scan transport contracts."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import PlainSerializer, BaseModel, JsonValue

from ..corpus.imports.inputs import ImportRecipe, MetadataValue
from datamodel_workflow.core.text_references import DocumentRef


type ResponseTimestamp = Annotated[
    datetime, PlainSerializer(lambda value: value.isoformat(), return_type=str)
]


class ImportConnection(BaseModel):
    id: str
    label: str
    max_records: int
    recipe: ImportRecipe


class ImportCapabilities(BaseModel):
    can_import: bool
    can_scan: bool
    formats: list[Literal["csv", "json", "text"]]
    max_bytes: int
    max_records: int
    connections: list[ImportConnection]


class CorpusRecordSummary(BaseModel):
    document_id: str
    current: DocumentRef
    preview: str


class CorpusRecordPage(BaseModel):
    items: list[CorpusRecordSummary]
    next_after: str | None


class ImportSource(BaseModel):
    kind: Literal["upload", "installed_mongo"]
    connection_id: str
    locator: str


class AbsenceDecisionView(BaseModel):
    document_id: str
    action: Literal["keep", "exclude"]
    actor_id: str
    reason: str
    decided_at: str
    operation_id: str
    decision_revision: int
    reviewed_document: DocumentRef | None


class ImportRow(BaseModel):
    document_id: str
    revision: str
    current_revision: str | None
    status: Literal[
        "added",
        "changed",
        "unchanged",
        "conflict",
        "unresolved_removal",
        "kept_absent",
        "excluded_absent",
    ]
    row_locator: str
    text_sha256: str | None = None
    base_revision: str | None = None
    metadata: dict[str, MetadataValue] | None = None
    absence_decision: AbsenceDecisionView | None = None


class ImportCounts(BaseModel):
    added: int
    changed: int
    unchanged: int
    conflict: int
    unresolved_removal: int | None = None
    kept_absent: int | None = None
    excluded_absent: int | None = None


class ImportPreview(BaseModel):
    import_id: str
    project_id: str
    corpus_id: str
    owner_id: str
    source: ImportSource
    source_sha256: str
    recipe: ImportRecipe
    recipe_sha256: str
    rights: dict[str, JsonValue]
    created_at: ResponseTimestamp
    retrieved_at: ResponseTimestamp
    state: Literal["staged", "activated"]
    activation_ready: bool
    next_after: str | None
    preview_sha256: str
    visibility_version: int
    counts: ImportCounts
    rows: list[ImportRow]
    rows_truncated: bool | None = None
    rows_next_after: str | None = None
    conflicts: list[str]


class ImportRowPage(BaseModel):
    items: list[ImportRow]
    next_after: str | None
    preview_sha256: str


class ImportSummary(BaseModel):
    import_id: str
    source: ImportSource
    source_sha256: str
    created_at: ResponseTimestamp
    state: Literal["staged", "activated"]


class ImportPage(BaseModel):
    items: list[ImportSummary]


class ImportRecordText(BaseModel):
    document: DocumentRef
    sections: list[str]


class ImportRecord(BaseModel):
    document_id: str
    row_locator: str
    metadata: dict[str, MetadataValue]
    proposed: ImportRecordText | None
    current: ImportRecordText | None
    base: ImportRecordText | None
    absence_decision: AbsenceDecisionView | None = None


class AbsenceCounts(BaseModel):
    unresolved_removal: int
    kept_absent: int
    excluded_absent: int


class AbsenceDecisionResult(BaseModel):
    decision: AbsenceDecisionView
    preview_sha256: str
    counts: AbsenceCounts
    conflict_delta: int
    row: ImportRow


class ScanView(BaseModel):
    scan_id: str
    project_id: str
    corpus_id: str
    owner_id: str
    operation_id: str
    created_at: ResponseTimestamp
    connection_id: str
    status: str
    generation_import_id: str | None
    page_count: int
    next_after: str | None
    terminal: bool
    failure_kind: str | None
    first_retrieved_at: ResponseTimestamp | None
    last_retrieved_at: ResponseTimestamp | None
    observed_scan: Literal[True]


class ScanPage(BaseModel):
    items: list[ScanView]
    next_after: str | None
