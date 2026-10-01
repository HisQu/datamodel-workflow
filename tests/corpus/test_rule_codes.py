"""Corpus rule contracts use injected storage and never contact a database."""

from datamodel_workflow.corpus.models import RevisionCandidate

from dataclasses import replace
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from datamodel_workflow.runtime.corpus.derivative_store import DerivativeStore
from datamodel_workflow.corpus.derivatives import segment_lines
from datamodel_workflow.corpus.imports.inputs import (
    ImportInputError,
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
    parse_records,
)
from datamodel_workflow.runtime.corpus.imports.review import ImportReviewer
from datamodel_workflow.runtime.corpus.imports.scan import ScanService
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.corpus.models import CorpusScope, SourceRevision, valid_id
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.corpus.revision_encoding import (
    source_revision_from_row,
    encode_source_listing_cursor,
    decode_source_history_cursor,
    decode_source_listing_cursor,
    validate_source_sections,
    history_cursor,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest


@pytest.fixture
def repository():
    database = MagicMock()
    collections = {}

    def collection(name):
        if name not in collections:
            collections[name] = MagicMock(database=database)
        return collections[name]

    database.__getitem__.side_effect = collection
    return CorpusRepository(database)


@pytest.mark.parametrize(
    "field,code",
    [
        ("document_id", "corpus.source.document_id"),
        ("revision", "corpus.source.revision"),
        ("author_id", "corpus.source.author_id"),
        ("reason", "corpus.source.reason"),
        ("origin", "corpus.source.origin"),
    ],
)
@pytest.mark.parametrize("invalid", ["", " padded", "x\x00", "\ud800"])
def test_candidate_identity_rejects_only_the_changed_field(
    repository, field, code, invalid
):
    scope = CorpusScope("project", "corpus")
    fields = dict(
        document_id="document",
        revision="revision",
        author_id="author",
        reason="reviewed correction",
        origin="manual",
        sections=("Exact text",),
        parent=None,
        fingerprint="fingerprint",
    )
    original = repository.candidate_row(scope, RevisionCandidate(**fields))
    with pytest.raises(InvalidRequest) as failure:
        repository.candidate_row(scope, RevisionCandidate(**{**fields, field: invalid}))
    assert failure.value.code == code
    assert (
        repository.candidate_row(scope, RevisionCandidate(**fields))["document"]
        == original["document"]
    )


@pytest.mark.parametrize(
    "project,corpus,code",
    [
        ("", "corpus", "corpus.scope.project_id"),
        ("project", "", "corpus.scope.corpus_id"),
    ],
)
def test_scope_is_a_command_boundary_while_identity_parser_stays_value_error(
    project, corpus, code
):
    assert CorpusScope("project", "corpus").corpus_id == "corpus"
    with pytest.raises(InvalidRequest) as failure:
        CorpusScope(project, corpus)
    assert failure.value.code == code
    with pytest.raises(ValueError):
        valid_id("", "document ID")
    assert valid_id("document", "document ID") == "document"


@pytest.mark.parametrize(
    "parts,code",
    [
        ("text", "corpus.source.section_type"),
        (("text", 7), "corpus.source.section_type"),
        ((), "corpus.source.section_limit"),
        (("one", "two", "three"), "corpus.source.section_limit"),
        (("",), "corpus.source.text_limit"),
        (("123456",), "corpus.source.text_limit"),
        (("\ud800",), "corpus.source.text_encoding"),
    ],
)
def test_source_text_shape_count_size_and_encoding_are_distinct(parts, code):
    assert validate_source_sections(("ab", "cd"), 2, 5) == ("ab", "cd")
    with pytest.raises(InvalidRequest) as failure:
        validate_source_sections(parts, 2, 5)
    assert failure.value.code == code


@pytest.mark.parametrize(
    "ids,code",
    [
        (["a", "a"], "corpus.source.duplicate_ids"),
        (["a"] * 10_001, "corpus.source.batch_limit"),
        (["a", ""], "corpus.source.document_id"),
    ],
)
def test_current_batch_rules_reject_before_storage(ids, code):
    assert CorpusRepository._current_ids(["a", "b"]) == ("a", "b")
    with pytest.raises(InvalidRequest) as failure:
        CorpusRepository._current_ids(ids)
    assert failure.value.code == code


def test_listing_cursor_binds_identity_and_query_without_leaking_identity_rule():
    scope = CorpusScope("project", "corpus")
    cursor = encode_source_listing_cursor(scope, 4, "document", "doc")
    assert decode_source_listing_cursor(cursor, scope, "doc") == (4, "document")
    for invalid, selected, query in (
        ("bad-base64", scope, "doc"),
        (cursor, CorpusScope("project", "other"), "doc"),
        (cursor, scope, "other"),
        (encode_source_listing_cursor(scope, 4, "", "doc"), scope, "doc"),
    ):
        with pytest.raises(InvalidRequest) as failure:
            decode_source_listing_cursor(invalid, selected, query)
        assert failure.value.code == "corpus.source.cursor"


def test_history_and_derivative_cursor_errors_preserve_their_own_contract(repository):
    scope = CorpusScope("project", "corpus")
    row = repository.candidate_row(
        scope,
        RevisionCandidate(
            document_id="document",
            sections=("text",),
            revision="revision",
            parent=None,
            author_id="author",
            reason="review",
            origin="manual",
            fingerprint="fingerprint",
        ),
    )
    from datamodel_workflow.corpus.models import SourceRevisionSummary

    source = source_revision_from_row(row)
    summary = SourceRevisionSummary(
        document=source.document,
        parent=None,
        author_id="author",
        reason="review",
        created_at=source.created_at,
        sequence=1,
    )
    assert decode_source_history_cursor(history_cursor(summary))[0] == 1
    with pytest.raises(InvalidRequest) as failure:
        decode_source_history_cursor("bad-base64")
    assert failure.value.code == "corpus.history.cursor"
    facts = {"reviewed_at": datetime.now(UTC), "_id": "a" * 64}
    cursor = DerivativeStore._cursor(scope, "document", facts)
    assert DerivativeStore._parse_cursor(scope, "document", cursor)[1] == facts["_id"]
    with pytest.raises(InvalidRequest) as failure:
        DerivativeStore._parse_cursor(scope, "foreign", cursor)
    assert failure.value.code == "corpus.derivative.cursor"


def test_segmentation_budget_and_empty_output_are_caller_rules(repository):
    row = repository.candidate_row(
        CorpusScope("p", "c"),
        RevisionCandidate(
            document_id="d",
            sections=("line",),
            revision="r",
            parent=None,
            author_id="a",
            reason="review",
            origin="manual",
            fingerprint="fingerprint",
        ),
    )
    source = source_revision_from_row(row)
    assert len(segment_lines(source, "lines", max_segments=1).segments) == 1
    with pytest.raises(InvalidRequest) as failure:
        segment_lines(source, "lines", max_segments=0)
    assert failure.value.code == "corpus.segmentation.segment_budget"
    from datamodel_workflow.core.text_references import document_reference

    empty = SourceRevision(
        document_reference(
            project_id="p", corpus_id="c", document_id="empty", revision="r", text="\n"
        ),
        ("\n",),
        None,
        "a",
        "review",
        datetime.now(UTC),
    )
    with pytest.raises(InvalidRequest) as failure:
        segment_lines(empty, "lines", max_segments=1)
    assert failure.value.code == "corpus.segmentation.empty"


@pytest.mark.parametrize(
    "operation,request_hash,after,code",
    [
        ("", "a" * 64, None, "corpus.operation_id"),
        ("operation", "A" * 64, None, "corpus.import.request_hash"),
        ("operation", "a" * 64, "", "corpus.import.page_cursor"),
    ],
)
def test_import_page_identity_rules(operation, request_hash, after, code):
    ImportService._validate_page_identity("operation", "a" * 64, None, "next")
    with pytest.raises(InvalidRequest) as failure:
        ImportService._validate_page_identity(operation, request_hash, after, None)
    assert failure.value.code == code


@pytest.mark.parametrize(
    "source_changes,rights,instant,code",
    [
        ({"extra": "value"}, {}, datetime.now(UTC), "corpus.import.source_fields"),
        ({"locator": ""}, {}, datetime.now(UTC), "corpus.import.locator"),
        ({"kind": "unknown"}, {}, datetime.now(UTC), "corpus.import.source_kind"),
        (
            {"upstream_revision": ""},
            {},
            datetime.now(UTC),
            "corpus.import.upstream_revision",
        ),
        ({}, {"license": 7}, datetime.now(UTC), "corpus.import.rights"),
        ({}, {}, datetime(2026, 9, 30), "corpus.import.retrieval_timezone"),
    ],
)
def test_import_source_metadata_rules(source_changes, rights, instant, code):
    source = {"kind": "upload", "connection_id": "file", "locator": "input.csv"}
    expected = ImportService._validate_source_details(source, {}, datetime.now(UTC))
    assert expected[0] == {} and expected[1].tzinfo is UTC
    with pytest.raises(InvalidRequest) as failure:
        ImportService._validate_source_details(
            {**source, **source_changes}, rights, instant
        )
    assert failure.value.code == code


def test_import_byte_limits_and_parser_integrity_are_different_failures(repository):
    service = ImportService(repository, ImportLimits(max_bytes=5))
    recipe = ImportRecipe(version=1, format="text", document_id="document")
    parsed = parse_import_bytes(b"text", recipe, service.limits)
    service._validate_import_bytes(b"text", parsed)
    with pytest.raises(InvalidRequest) as failure:
        service._validate_import_bytes(b"too big", parsed)
    assert failure.value.code == "corpus.import.byte_limit"
    with pytest.raises(IntegrityViolation) as failure:
        service._validate_import_bytes(b"text", replace(parsed, source_sha256="a" * 64))
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_stored_head_identity_is_integrity_failure(repository):
    scope = CorpusScope("project", "corpus")
    row = repository.candidate_row(
        scope,
        RevisionCandidate(
            document_id="document",
            sections=("text",),
            revision="revision",
            parent=None,
            author_id="author",
            reason="review",
            origin="manual",
            fingerprint="fingerprint",
        ),
    )
    head = {
        "project_id": "",
        "corpus_id": "corpus",
        "document_id": "document",
        "pending_revision": "revision",
        "current_revision": "revision",
    }
    with pytest.raises(IntegrityViolation) as failure:
        await repository._flush_pending(head)
    assert failure.value.code == "integrity_violation"
    repository.recover_head = AsyncMock(return_value={"original_revision": ""})
    with pytest.raises(IntegrityViolation) as failure:
        await repository.original(scope, "document")
    assert failure.value.code == "integrity_violation"
    repository.recover_head.return_value = {"original_revision": "revision"}
    repository.revisions.find_one = AsyncMock(return_value=row)
    assert (
        await repository.original(scope, "document")
        == source_revision_from_row(row).document
    )


@pytest.mark.asyncio
async def test_stored_manifest_scope_is_integrity_failure(repository):
    reviewer = ImportReviewer(repository)
    reviewer.receipts.find_one = AsyncMock(return_value=None)
    with pytest.raises(IntegrityViolation) as failure:
        await reviewer._review(
            {"_id": "import", "project_id": "", "corpus_id": "corpus"}
        )
    assert failure.value.code == "integrity_violation"
    assert (
        reviewer.identity(CorpusScope("project", "corpus"), "owner")["owner_id"]
        == "owner"
    )


@pytest.mark.asyncio
async def test_worker_policy_is_an_internal_invariant(repository):
    reader = AsyncMock()
    scans = ScanService(
        ImportService(repository, ImportLimits()), connections=(), reader=reader
    )
    assert (
        await scans.claim_next(
            CorpusScope("project", "corpus"), now=datetime.now(UTC), lease_seconds=1
        )
        is None
    )
    with pytest.raises(IntegrityViolation) as failure:
        await scans.claim_next(
            CorpusScope("project", "corpus"), now=datetime.now(UTC), lease_seconds=0
        )
    assert failure.value.code == "integrity_violation"
    reader.assert_not_called()

    with pytest.raises(IntegrityViolation) as failure:
        CorpusRepository(repository.heads.database, max_sections=0)
    assert failure.value.code == "integrity_violation"


@pytest.mark.parametrize(
    "format,raw,code",
    [
        ("csv", b"", "corpus.import.csv_header_required"),
        ("csv", b"id,text\n", "corpus.import.csv_empty"),
        ("csv", b"id,\na,A", "corpus.import.csv_empty_field"),
        ("csv", b'id,text\na,"unterminated', "corpus.import.csv_syntax"),
        ("json", b"{", "corpus.import.json_syntax"),
        ("json", b"{}", "corpus.import.json_records"),
        ("json", b'[{"id":"","text":"A"}]', "corpus.import.document_id"),
    ],
)
def test_file_parser_errors_keep_specific_codes(format, raw, code):
    recipe = ImportRecipe(
        version=1, format=format, id_field="id", text_fields=("text",)
    )
    valid = b"id,text\na,A" if format == "csv" else b'[{"id":"a","text":"A"}]'
    assert (
        parse_import_bytes(valid, recipe, ImportLimits()).records[0].document_id == "a"
    )
    with pytest.raises(ImportInputError) as failure:
        parse_import_bytes(raw, recipe, ImportLimits())
    assert failure.value.code == code


@pytest.mark.parametrize(
    "rows,changes,code",
    [
        ([], {}, "corpus.import.record_page"),
        ([7], {}, "corpus.import.record_type"),
        (
            [{"id": "a", "text": "A", "meta": "\ud800"}],
            {},
            "corpus.import.metadata_encoding",
        ),
        (
            [{"id": "a", "text": "A", "meta": float("inf")}],
            {},
            "corpus.import.metadata_finite",
        ),
        (
            [{"id": "a", "text": "A", "meta": "long"}],
            {"max_metadata_characters": 3},
            "corpus.import.metadata_limit",
        ),
        (
            [{"id": "a", "text": "A", "meta": "M"}],
            {"max_bytes": 2},
            "corpus.import.selected_byte_limit",
        ),
    ],
)
def test_record_parser_rules_with_valid_neighboring_record(rows, changes, code):
    recipe = ImportRecipe(
        version=1,
        format="json",
        id_field="id",
        text_fields=("text",),
        metadata_fields=("meta",),
    )
    good = [{"id": "a", "text": "A", "meta": "M"}]
    assert parse_records(good, recipe, ImportLimits())[0].metadata == {"meta": "M"}
    with pytest.raises(ImportInputError) as failure:
        parse_records(rows, recipe, ImportLimits(**changes))
    assert failure.value.code == code


def test_import_input_type_and_record_recipe_are_distinct():
    recipe = ImportRecipe(version=1, format="text", document_id="a")
    assert parse_import_bytes(b"A", recipe, ImportLimits()).records[0].sections == (
        "A",
    )
    with pytest.raises(ImportInputError) as failure:
        parse_import_bytes("A", recipe, ImportLimits())
    assert failure.value.code == "corpus.import.input_type"
    with pytest.raises(ImportInputError) as failure:
        parse_records([{"id": "a", "text": "A"}], recipe, ImportLimits())
    assert failure.value.code == "corpus.import.record_recipe"


@pytest.mark.asyncio
async def test_stored_operation_scope_mismatch_is_integrity_failure(repository):
    service = ImportService(repository, ImportLimits())
    scope = CorpusScope("project", "corpus")
    repository.heads.database["corpus_import_manifests"].find_one = AsyncMock(
        return_value=None
    )
    assert await service.resume(scope, "owner", "operation", "a" * 64) is None
    service.manifests.find_one.return_value = {
        "project_id": "project",
        "corpus_id": "foreign",
        "owner_id": "owner",
        "request_sha256": "a" * 64,
    }
    with pytest.raises(IntegrityViolation) as failure:
        await service.resume(scope, "owner", "operation", "a" * 64)
    assert failure.value.code == "integrity_violation"
    with pytest.raises(IntegrityViolation) as failure:
        await service.assemble_generation(
            scope, "owner", operation_id="operation", page_import_ids=("page",)
        )
    assert failure.value.code == "integrity_violation"
    service.manifests.find_one.return_value["corpus_id"] = "corpus"
    service.preview = AsyncMock(return_value={"import_id": "import"})
    assert await service.resume(scope, "owner", "operation", "a" * 64) == {
        "import_id": "import"
    }
    with pytest.raises(InvalidRequest) as failure:
        await service.resume(scope, "owner", "operation", "b" * 64)
    assert failure.value.code == "corpus.import.request_reuse"
