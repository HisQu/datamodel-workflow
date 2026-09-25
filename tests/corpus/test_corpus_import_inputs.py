"""Pure file and connector-page import validation."""

import csv
import hashlib
import json
import subprocess
import sys

import pytest
from pydantic import ValidationError

from src.datamodel_workflow.corpus.imports.inputs import (
    ImportInputError,
    ImportLimits,
    ImportRecipe,
    parse_import_bytes,
    parse_records,
)


def recipe(format="csv", **kwargs):
    return ImportRecipe(version=1, format=format, id_field="id",
                        text_fields=("heading", "body"),
                        metadata_fields=("date",), **kwargs)


def test_csv_keeps_crlf_unicode_and_quoted_multiline_sections():
    raw = ('id,heading,body,date\r\n'
           'doc-1,Ä,"Line 1\r\nLine 2",1492\r\n'
           'doc-2,B,Plain,1500\r\n').encode()
    parsed = parse_import_bytes(raw, recipe(), ImportLimits())
    assert parsed.source_sha256 == hashlib.sha256(raw).hexdigest()
    assert [record.document_id for record in parsed.records] == ["doc-1", "doc-2"]
    assert parsed.records[0].sections == ("Ä", "Line 1\r\nLine 2")
    assert parsed.records[0].metadata == {"date": "1492"}
    assert parsed.records[0].text_sha256 == hashlib.sha256(
        "Ä\nLine 1\r\nLine 2".encode()).hexdigest()


def test_utf8_bom_is_explicitly_supported_but_bad_encoding_fails():
    raw = b"\xef\xbb\xbfid,heading,body,date\n1,A,B,1500\n"
    assert parse_import_bytes(raw, recipe(), ImportLimits()).records[0].document_id == "1"
    with pytest.raises(ImportInputError, match="invalid UTF-8 at byte"):
        parse_import_bytes(b"id,heading,body,date\n1,\xff,B,1500", recipe(), ImportLimits())


@pytest.mark.parametrize("raw, message", [
    (b"id,heading,body,date\n1,A,B,1500\n1,C,D,1501", "duplicate document ID"),
    (b"id,heading,date\n1,A,1500", "missing field 'body'"),
    (b"id,id,body,date\n1,A,B,1500", "duplicate field names"),
    (b"id,heading,body,date\n1,A,B", "expected 4 columns"),
])
def test_csv_rejects_whole_invalid_input_with_locator(raw, message):
    with pytest.raises(ImportInputError, match=message):
        parse_import_bytes(raw, recipe(), ImportLimits())


def test_json_selected_types_metadata_and_duplicate_keys():
    raw = ('[{"id":"α", "heading":"H", "body":"B", '
           '"date":1492}, {"id":"β", "heading":"K", '
           '"body":"L", "date":null}]').encode()
    parsed = parse_import_bytes(raw, recipe("json"), ImportLimits())
    assert [record.metadata["date"] for record in parsed.records] == [1492, None]
    for invalid, message in [
        (b'[{"id":"x","heading":2,"body":"B","date":1}]', "must be a string or list"),
        (b'[{"id":"x","heading":"A","body":"B","date":{}}]', "must be scalar"),
        (b'[{"id":"x","id":"y","heading":"A","body":"B","date":1}]', "duplicate key"),
        (b'[{"id":"x","heading":"A","body":"B","date":NaN}]', "nonstandard number"),
        (b'[{"id":"x","heading":"\\ud800","body":"B","date":1}]', "valid UTF-8"),
        ((b'[{"id":"x","heading":"A","body":"B","date":1},'
          b'{"id":"x","heading":"A","body":"B","date":2}]'), "duplicate document ID"),
    ]:
        with pytest.raises(ImportInputError, match=message):
            parse_import_bytes(invalid, recipe("json"), ImportLimits())


def test_limits_and_explicit_text_id():
    with pytest.raises(ValidationError, match="explicit document_id"):
        ImportRecipe(version=1, format="text")
    text_recipe = ImportRecipe(version=1, format="text", document_id="document")
    raw = "One\r\nÄ".encode()
    record = parse_import_bytes(raw, text_recipe, ImportLimits()).records[0]
    assert record.sections == ("One\r\nÄ",)
    with pytest.raises(ImportInputError, match="exceeds 3 bytes"):
        parse_import_bytes(raw, text_recipe, ImportLimits(max_bytes=3))
    with pytest.raises(ImportInputError, match="text limit"):
        parse_import_bytes(raw, text_recipe, ImportLimits(max_text_characters=3))
    with pytest.raises(ImportInputError, match="exceeds 1 records"):
        parse_import_bytes(b"id,heading,body,date\n1,A,B,0\n2,C,D,0",
                           recipe(), ImportLimits(max_records=1))


def test_decoded_connector_page_reuses_record_validation_and_locators():
    page = [{"id": "a", "heading": "A", "body": "B", "date": True}]
    records = parse_records(page, recipe("json"), ImportLimits(),
                            locator_prefix="Mongo page 2 row", start_index=51)
    assert records[0].row_locator == "Mongo page 2 row 51"
    with pytest.raises(ImportInputError, match="Mongo page 2 row 51: missing field"):
        parse_records([{"id": "a"}], recipe("json"), ImportLimits(),
                      locator_prefix="Mongo page 2 row", start_index=51)


def test_ordered_text_fields_flatten_string_and_list_without_normalization():
    raw = (b'[{"id":"x","heading":"Head\\r\\n",'
           b'"body":["First","Second\\nline"],"date":null}]')
    record = parse_import_bytes(raw, recipe("json"), ImportLimits()).records[0]
    assert record.sections == ("Head\r\n", "First", "Second\nline")
    for body, message in [(["one", 2], "list of strings"), ([], "too many text sections")]:
        row = {"id": "x", "heading": [] if body == [] else "H",
               "body": body, "date": None}
        with pytest.raises(ImportInputError, match=message):
            parse_records([row], recipe("json"), ImportLimits())


def test_json_nonfinite_and_bson_integer_range_are_import_errors():
    for number in (b"NaN", b"Infinity", b"-Infinity", b"1e999"):
        raw = b'[{"id":"x","heading":"A","body":"B","date":' + number + b"}]"
        with pytest.raises(ImportInputError, match="nonstandard|nonfinite"):
            parse_import_bytes(raw, recipe("json"), ImportLimits())
    huge = (b'[{"id":"x","heading":"A","body":"B","date":'
            + str(2**63).encode() + b"}]")
    with pytest.raises(ImportInputError, match="signed 64-bit range"):
        parse_import_bytes(huge, recipe("json"), ImportLimits())


def test_json_allows_deep_unselected_content_until_stdlib_decoder_limit():
    nested = b"[" * 120 + b"0" + b"]" * 120
    raw = (b'[{"id":"x","heading":"A","body":"B","date":null,"unused":'
           + nested + b"}]")
    assert parse_import_bytes(raw, recipe("json"), ImportLimits()).records[0].document_id == "x"

    depth = sys.getrecursionlimit()
    while depth <= 16 * sys.getrecursionlimit():
        too_deep = b"[" * depth + b"0" + b"]" * depth
        try:
            json.loads(too_deep)
        except RecursionError:
            with pytest.raises(ImportInputError, match="supported nesting"):
                parse_import_bytes(too_deep, recipe("json"), ImportLimits())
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
        [sys.executable, "-c", (
            "import csv; before = csv.field_size_limit(); "
            "import src.datamodel_workflow.corpus.imports.inputs; "
            "assert csv.field_size_limit() == before"
        )], capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr


def test_csv_limit_is_restored_after_success_and_validation_error():
    original = csv.field_size_limit()
    csv.field_size_limit(64)
    try:
        field = "x" * 150_000
        raw = f"id,heading,body,date\n1,{field},B,1492\n".encode()
        assert parse_import_bytes(raw, recipe(), ImportLimits()).records[0].sections[0] == field
        assert csv.field_size_limit() == 64
        with pytest.raises(ImportInputError, match="source text requires 1 to 10 characters"):
            parse_import_bytes(raw, recipe(), ImportLimits(max_text_characters=10))
        assert csv.field_size_limit() == 64
    finally:
        csv.field_size_limit(original)
