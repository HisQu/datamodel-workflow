"""Spec: content.md D-18 and the orchestrator's D1 (a) of 3 Dec: a corpus's uploads run one
import Workflow, which takes one kind of file. One `.jsonl` or `.ndjson` file is document
records, with at most the corpus's new segmentation beside it; anything else is documents. An
upload of the other kind is refused before anything is written, with a cause that names both
kinds. The import reads a records file whole, so records larger than one corpus import
(`content.maximum_import_bytes`) are refused too, at upload as in the Run."""

from __future__ import annotations

import pytest

from dmw.content.process.workflow_purposes import WorkflowPurpose
from dmw.content.public.git_host import (
    require_import_kind,
    require_records_within_import_bound,
    upload_kind,
    workflow_import_kind,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.problem_causes import ImportFileKind

RECORDS = ImportFileKind.DOCUMENT_RECORDS
DOCUMENTS = ImportFileKind.DOCUMENTS


@pytest.mark.parametrize(
    ("paths", "kind"),
    [
        (["register.jsonl"], RECORDS),
        (["volumes/Register 1.NDJSON"], RECORDS),
        (["letters/ortwin.txt"], DOCUMENTS),
        (["a.jsonl", "b.jsonl"], DOCUMENTS),
        (["register.jsonl", "notes.md"], DOCUMENTS),
        (["register.json"], DOCUMENTS),
        # The corpus's new segmentation may come beside the records, and only that.
        (["dmw-segmentation.json", "register.jsonl"], RECORDS),
        (["dmw-segmentation.json"], DOCUMENTS),
        (["dmw-segmentation.json", "register.jsonl", "notes.md"], DOCUMENTS),
        (["texts/dmw-segmentation.json", "register.jsonl"], DOCUMENTS),
    ],
)
def test_one_records_file_is_records_and_anything_else_documents(
    paths: list[str], kind: ImportFileKind
) -> None:
    assert upload_kind(paths) is kind


def test_only_the_records_purpose_takes_records() -> None:
    assert workflow_import_kind(WorkflowPurpose.IMPORT_DOCUMENT_RECORDS) is RECORDS
    # "Ingest text documents" and a project's own import name no purpose.
    assert workflow_import_kind(None) is DOCUMENTS


def test_an_upload_of_the_other_kind_is_refused_naming_both() -> None:
    require_import_kind(RECORDS, RECORDS)
    with pytest.raises(DmwError) as refused:
        require_import_kind(DOCUMENTS, RECORDS)
    assert refused.value.code is ErrorCode.IMPORT_KIND_MISMATCH
    assert refused.value.details == {
        "upload_kind": "documents",
        "workflow_kind": "document_records",
    }


def test_records_beyond_one_import_are_refused_naming_the_setting_and_documents_pass() -> None:
    bound = 1000
    require_records_within_import_bound(
        {"register.jsonl": 900, "dmw-segmentation.json": 100}, bound
    )
    # Documents are cut by a converter, so only the upload's own bound holds them.
    require_records_within_import_bound({"a.txt": 5000, "b.txt": 5000}, bound)
    with pytest.raises(DmwError) as refused:
        require_records_within_import_bound(
            {"register.jsonl": 900, "dmw-segmentation.json": 101}, bound
        )
    assert refused.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    assert refused.value.details == {"setting": "content.maximum_import_bytes", "limit": bound}
