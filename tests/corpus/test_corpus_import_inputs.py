"""Pure file and connector-page import validation."""

import csv
import hashlib
import json
import subprocess
import sys

import pytest
from pydantic import ValidationError

from datamodel_workflow.corpus.imports.inputs import (
    ImportInputError,
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
    parse_records,
)


def recipe(format="csv", **kwargs):
    return ImportRecipe(
        version=1,
        format=format,
        id_field="id",
        text_fields=("heading", "body"),
        metadata_fields=("date",),
        **kwargs,
    )


def test_csv_keeps_crlf_unicode_and_quoted_multiline_sections():
    raw = (
        "id,heading,body,date\r\n"
        'doc-1,Ä,"Line 1\r\nLine 2",1492\r\n'
        "doc-2,B,Plain,1500\r\n"
    ).encode()
    parsed = parse_import_bytes(raw, recipe(), ImportLimits())
    assert parsed.source_sha256 == hashlib.sha256(raw).hexdigest()
    assert [record.document_id for record in parsed.records] == ["doc-1", "doc-2"]
    assert parsed.records[0].sections == ("Ä", "Line 1\r\nLine 2")
    assert parsed.records[0].metadata == {"date": "1492"}
    assert (
        parsed.records[0].text_sha256
        == hashlib.sha256("Ä\nLine 1\r\nLine 2".encode()).hexdigest()
    )


def test_utf8_bom_is_explicitly_supported_but_bad_encoding_fails():
    raw = b"\xef\xbb\xbfid,heading,body,date\n1,A,B,1500\n"
    assert (
        parse_import_bytes(raw, recipe(), ImportLimits()).records[0].document_id == "1"
    )
    with pytest.raises(ImportInputError) as failure:
        parse_import_bytes(
            b"id,heading,body,date\n1,\xff,B,1500", recipe(), ImportLimits()
        )
    assert failure.value.code == "corpus.import.input_encoding"


@pytest.mark.parametrize(
    "raw,code",
    [
        pytest.param(
            b"id,heading,body,date\n1,A,B,1500\n1,C,D,1501",
            "corpus.import.duplicate_ids",
            id="duplicate-document-id",
        ),
        pytest.param(
            b"id,heading,date\n1,A,1500",
            "corpus.import.field_required",
            id="missing-text-field",
        ),
        pytest.param(
            b"id,id,body,date\n1,A,B,1500",
            "corpus.import.csv_duplicate_fields",
            id="duplicate-csv-field",
        ),
        pytest.param(
            b"id,heading,body,date\n1,A,B",
            "corpus.import.csv_columns",
            id="short-csv-row",
        ),
    ],
)
def test_csv_rejects_whole_invalid_input(raw, code):
    with pytest.raises(ImportInputError) as failure:
        parse_import_bytes(raw, recipe(), ImportLimits())
    assert failure.value.code == code


def test_json_selected_types_metadata_and_duplicate_keys():
    raw = (
        '[{"id":"\u03b1", "heading":"H", "body":"B", '
        '"date":1492}, {"id":"β", "heading":"K", '
        '"body":"L", "date":null}]'
    ).encode()
    parsed = parse_import_bytes(raw, recipe("json"), ImportLimits())
    assert [record.metadata["date"] for record in parsed.records] == [1492, None]
    for invalid, code in [
        (b'[{"id":"x","heading":2,"body":"B","date":1}]', "corpus.import.text_type"),
        (
            b'[{"id":"x","heading":"A","body":"B","date":{}}]',
            "corpus.import.metadata_type",
        ),
        (
            b'[{"id":"x","id":"y","heading":"A","body":"B","date":1}]',
            "corpus.import.json_duplicate_keys",
        ),
        (
            b'[{"id":"x","heading":"A","body":"B","date":NaN}]',
            "corpus.import.json_number",
        ),
        (
            b'[{"id":"x","heading":"\\ud800","body":"B","date":1}]',
            "corpus.import.text_encoding",
        ),
        (
            b'[{"id":"x","heading":"A","body":"B","date":1},'
            b'{"id":"x","heading":"A","body":"B","date":2}]',
            "corpus.import.duplicate_ids",
        ),
    ]:
        with pytest.raises(ImportInputError) as failure:
            parse_import_bytes(invalid, recipe("json"), ImportLimits())
        assert failure.value.code == code


def test_limits_and_explicit_text_id():
    with pytest.raises(ValidationError) as missing_id:
        ImportRecipe(version=1, format="text")
    assert [(error["type"], error["loc"]) for error in missing_id.value.errors()] == [
        ("value_error", ())
    ]
    text_recipe = ImportRecipe(version=1, format="text", document_id="document")
    raw = "One\r\nÄ".encode()
    record = parse_import_bytes(raw, text_recipe, ImportLimits()).records[0]
    assert record.sections == ("One\r\nÄ",)
    with pytest.raises(ImportInputError) as failure:
        parse_import_bytes(raw, text_recipe, ImportLimits(max_bytes=3))
    assert failure.value.code == "corpus.import.byte_limit"
    with pytest.raises(ImportInputError) as failure:
        parse_import_bytes(raw, text_recipe, ImportLimits(max_text_characters=3))
    assert failure.value.code == "corpus.import.text_limit"
    with pytest.raises(ImportInputError) as failure:
        parse_import_bytes(
            b"id,heading,body,date\n1,A,B,0\n2,C,D,0",
            recipe(),
            ImportLimits(max_records=1),
        )
    assert failure.value.code == "corpus.import.record_limit"


def test_decoded_connector_page_reuses_record_validation_and_locators():
    page = [{"id": "a", "heading": "A", "body": "B", "date": True}]
    records = parse_records(
        page,
        recipe("json"),
        ImportLimits(),
        locator_prefix="Mongo page 2 row",
        start_index=51,
    )
    assert records[0].row_locator == "Mongo page 2 row 51"
    with pytest.raises(ImportInputError) as failure:
        parse_records(
            [{"id": "a"}],
            recipe("json"),
            ImportLimits(),
            locator_prefix="Mongo page 2 row",
            start_index=51,
        )
    assert failure.value.code == "corpus.import.field_required"
    assert failure.value.issues == ({"loc": ("Mongo page 2 row 51",)},)
    assert page == [{"id": "a", "heading": "A", "body": "B", "date": True}]
    assert (
        parse_records(
            page,
            recipe("json"),
            ImportLimits(),
            locator_prefix="Mongo page 2 row",
            start_index=51,
        )
        == records
    )


@pytest.mark.parametrize(
    "format,raw,locator",
    [
        ("csv", b"id,heading,date\na,A,1500", "CSV line 2"),
        ("json", b'[{"id":"a","heading":"A","date":1500}]', "JSON record 1"),
    ],
)
def test_file_record_errors_retain_structured_row_locator(format, raw, locator):
    with pytest.raises(ImportInputError) as failure:
        parse_import_bytes(raw, recipe(format), ImportLimits())
    assert failure.value.code == "corpus.import.field_required"
    assert failure.value.issues == ({"loc": (locator,)},)


def test_record_errors_preserve_existing_field_issues_and_exception(monkeypatch):
    from datamodel_workflow.corpus.imports import inputs

    problem = ImportInputError(
        "Injected metadata failure",
        code="corpus.import.metadata_type",
        issues=({"loc": ("date",), "type": "value_error"},),
    )

    def reject_metadata(*_):
        raise problem

    monkeypatch.setattr(inputs, "_record_metadata", reject_metadata)
    with pytest.raises(ImportInputError) as failure:
        parse_records(
            [{"id": "a", "heading": "A", "body": "B", "date": True}],
            recipe("json"),
            ImportLimits(),
            locator_prefix="Mongo page 2 row",
            start_index=51,
        )
    assert failure.value is problem
    assert failure.value.code == "corpus.import.metadata_type"
    assert failure.value.issues == (
        {"loc": ("Mongo page 2 row 51", "date"), "type": "value_error"},
    )


def test_ordered_text_fields_flatten_string_and_list_without_normalization():
    raw = (
        b'[{"id":"x","heading":"Head\\r\\n",'
        b'"body":["First","Second\\nline"],"date":null}]'
    )
    record = parse_import_bytes(raw, recipe("json"), ImportLimits()).records[0]
    assert record.sections == ("Head\r\n", "First", "Second\nline")
    for body, code in [
        (["one", 2], "corpus.import.text_type"),
        ([], "corpus.import.section_limit"),
    ]:
        row = {
            "id": "x",
            "heading": [] if body == [] else "H",
            "body": body,
            "date": None,
        }
        with pytest.raises(ImportInputError) as failure:
            parse_records([row], recipe("json"), ImportLimits())
        assert failure.value.code == code


def test_json_nonfinite_and_bson_integer_range_are_import_errors():
    for number, code in (
        (b"NaN", "corpus.import.json_number"),
        (b"Infinity", "corpus.import.json_number"),
        (b"-Infinity", "corpus.import.json_number"),
        (b"1e999", "corpus.import.json_finite"),
    ):
        raw = b'[{"id":"x","heading":"A","body":"B","date":' + number + b"}]"
        with pytest.raises(ImportInputError) as failure:
            parse_import_bytes(raw, recipe("json"), ImportLimits())
        assert failure.value.code == code
    huge = b'[{"id":"x","heading":"A","body":"B","date":' + str(2**63).encode() + b"}]"
    with pytest.raises(ImportInputError) as failure:
        parse_import_bytes(huge, recipe("json"), ImportLimits())
    assert failure.value.code == "corpus.import.metadata_integer_range"


def test_json_allows_deep_unselected_content_until_stdlib_decoder_limit():
    nested = b"[" * 120 + b"0" + b"]" * 120
    raw = b'[{"id":"x","heading":"A","body":"B","date":null,"unused":' + nested + b"}]"
    assert (
        parse_import_bytes(raw, recipe("json"), ImportLimits()).records[0].document_id
        == "x"
    )

    depth = sys.getrecursionlimit()
    while depth <= 16 * sys.getrecursionlimit():
        too_deep = b"[" * depth + b"0" + b"]" * depth
        try:
            json.loads(too_deep)
        except RecursionError:
            with pytest.raises(ImportInputError) as failure:
                parse_import_bytes(too_deep, recipe("json"), ImportLimits())
            assert failure.value.code == "corpus.import.json_complexity"
            break
        depth *= 2
    else:
        pytest.fail("stdlib JSON decoder did not reach its recursion limit")


def test_csv_field_over_previous_stdlib_default_is_valid_under_configured_limit():
    field = "ä" * 150_000
    raw = f"id,heading,body,date\n1,{field},B,1492\n".encode()
    parsed = parse_import_bytes(raw, recipe(), ImportLimits())
    assert parsed.records[0].sections[0] == field


def test_importing_csv_parser_does_not_change_process_field_limit():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import csv; before = csv.field_size_limit(); "
                "import datamodel_workflow.corpus.imports.inputs; "
                "assert csv.field_size_limit() == before"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_csv_limit_is_restored_after_success_and_validation_error():
    original = csv.field_size_limit()
    csv.field_size_limit(64)
    try:
        field = "x" * 150_000
        raw = f"id,heading,body,date\n1,{field},B,1492\n".encode()
        assert (
            parse_import_bytes(raw, recipe(), ImportLimits()).records[0].sections[0]
            == field
        )
        assert csv.field_size_limit() == 64
        with pytest.raises(ImportInputError) as failure:
            parse_import_bytes(raw, recipe(), ImportLimits(max_text_characters=10))
        assert failure.value.code == "corpus.import.text_limit"
        assert csv.field_size_limit() == 64
    finally:
        csv.field_size_limit(original)
