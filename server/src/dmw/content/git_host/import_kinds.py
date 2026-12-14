"""Which kind of file a local import takes (content.md D-18).

A corpus's uploads all run the one import Workflow its first upload pinned, and a Workflow takes
one kind of file. Document records are a single JSON Lines file (D-7), with at most a new
segmentation for the corpus beside it (`dmw-segmentation.json`, D-6), which "Update the corpus
from document records" (purpose `import_document_records`) imports as it is; any other upload
is documents, which a converter cuts into documents ("Ingest text documents", or a project's
own import). An upload of the other kind is refused before anything is written, naming both
kinds (the orchestrator, 3 Dec, D1 (a): one import Workflow per corpus, no new stored field).
The import reads a records file whole, so a records upload larger than one corpus import
(`content.maximum_import_bytes`) is refused at upload too, not first in its Run.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.problem_causes import ImportFileKind, ImportKindMismatchCause

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

DOCUMENT_RECORDS_SUFFIXES: Final = (".jsonl", ".ndjson")
"""The names a document records file (D-7) has; the web app reads the same rule."""
SEGMENTATION_FILE: Final = "dmw-segmentation.json"
"""Beside a records file, at the top: the corpus's new segmentation (D-6), which the import
brings as a JSON body's `segmentation` does. The web app writes it under this name."""


def is_document_records_path(path: str) -> bool:
    return path.lower().endswith(DOCUMENT_RECORDS_SUFFIXES)


def records_file_of(paths: Sequence[str]) -> str | None:
    """The one document records file of an upload that is records, with at most the
    segmentation file beside it; `None` for documents, one such file among others included."""
    rest = [path for path in paths if path != SEGMENTATION_FILE]
    if len(rest) == 1 and len(paths) - len(rest) <= 1 and is_document_records_path(rest[0]):
        return rest[0]
    return None


def upload_kind(paths: Sequence[str]) -> ImportFileKind:
    if records_file_of(paths) is not None:
        return ImportFileKind.DOCUMENT_RECORDS
    return ImportFileKind.DOCUMENTS


def workflow_import_kind(purpose: WorkflowPurpose | None) -> ImportFileKind:
    if purpose is WorkflowPurpose.IMPORT_DOCUMENT_RECORDS:
        return ImportFileKind.DOCUMENT_RECORDS
    return ImportFileKind.DOCUMENTS


def require_import_kind(upload: ImportFileKind, workflow: ImportFileKind) -> None:
    if upload is workflow:
        return
    raise DmwError(
        ErrorCode.IMPORT_KIND_MISMATCH,
        f"This corpus's uploads run an import of {workflow.value.replace('_', ' ')}; "
        f"this upload is {upload.value.replace('_', ' ')}.",
        details=ImportKindMismatchCause(upload_kind=upload, workflow_kind=workflow).model_dump(
            mode="json"
        ),
    )


def require_records_within_import_bound(sizes: Mapping[str, int], maximum_bytes: int) -> None:
    """A records upload's file and segmentation, by path and size, fit one corpus import, as
    an import body over HTTP must (`request_body.py`); documents pass, as a converter cuts them."""
    records = records_file_of(list(sizes))
    if records is None:
        return
    if sizes[records] + sizes.get(SEGMENTATION_FILE, 0) > maximum_bytes:
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            f"The import exceeds the limit content.maximum_import_bytes = {maximum_bytes}.",
            details={"setting": "content.maximum_import_bytes", "limit": maximum_bytes},
        )
