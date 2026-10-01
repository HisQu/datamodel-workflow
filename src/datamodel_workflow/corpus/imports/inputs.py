"""Pure, bounded decoding of file and connector-page corpus inputs.

The caller retains original bytes and assigns corpus-scoped identity, provenance,
and activation. This module neither reads files nor writes source revisions.
"""

from __future__ import annotations

from datamodel_workflow.core.errors import InvalidRequest

import csv
import hashlib
import io
import json
import math
import threading
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Literal, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator

from datamodel_workflow.core.content_hash import utf8_sha256
from ..models import is_valid_id, valid_id

type MetadataValue = str | int | float | bool | None
_CSV_LIMIT_LOCK = threading.Lock()


class ImportRecipe(BaseModel):
    """Declarative selection of external IDs, exact text and metadata fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    version: Literal[1]
    format: Literal["csv", "json", "text"]
    id_field: str | None = None
    text_fields: tuple[str, ...] = ()
    metadata_fields: tuple[str, ...] = ()
    document_id: str | None = None
    csv_delimiter: str = ","

    @model_validator(mode="after")
    def _valid_selection(self) -> ImportRecipe:
        if self.format == "text":
            if self.document_id is None:
                raise ValueError("text imports require an explicit document_id")
            valid_id(self.document_id, "document ID")
            if self.id_field is not None or self.text_fields or self.metadata_fields:
                raise ValueError("text imports cannot select record fields")
        else:
            if (
                self.document_id is not None
                or not self.id_field
                or not self.text_fields
            ):
                raise ValueError("CSV/JSON imports require id_field and text_fields")
            fields = (self.id_field, *self.text_fields, *self.metadata_fields)
            if len(fields) != len(set(fields)) or len(fields) > 100:
                raise ValueError("selected fields must be unique and at most 100")
            for field in fields:
                valid_id(field, "field name")
        if len(self.csv_delimiter) != 1 or self.csv_delimiter in '\r\n\x00"':
            raise ValueError("csv_delimiter must be one non-newline character")
        if self.format != "csv" and self.csv_delimiter != ",":
            raise ValueError("csv_delimiter applies only to CSV")
        return self


class ImportLimits(BaseModel):
    """Shared upload/page budget; callers may set smaller installation limits."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    max_bytes: int = Field(default=10_000_000, ge=1, le=100_000_000)
    max_records: int = Field(default=10_000, ge=1, le=100_000)
    max_text_characters: int = Field(default=200_000, ge=1, le=200_000)
    max_sections: int = Field(default=1_000, ge=1, le=1_000)
    max_metadata_characters: int = Field(default=10_000, ge=1, le=100_000)


@dataclass(frozen=True)
class ParsedRecord:
    document_id: str
    sections: tuple[str, ...]
    metadata: dict[str, MetadataValue]
    row_locator: str
    text_sha256: str


@dataclass(frozen=True)
class ParsedImport:
    source_sha256: str
    records: tuple[ParsedRecord, ...]


class ImportInputError(InvalidRequest):
    """One invalid input aborts the complete parse before staging."""


def _decode(raw: bytes, limits: ImportLimits) -> str:
    if not isinstance(raw, bytes):
        raise ImportInputError("input must be bytes", code="corpus.import.input_type")
    if len(raw) > limits.max_bytes:
        raise ImportInputError(
            f"input exceeds {limits.max_bytes} bytes", code="corpus.import.byte_limit"
        )
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ImportInputError(
            f"invalid UTF-8 at byte {error.start}", code="corpus.import.input_encoding"
        ) from error


def _record_metadata(
    row: dict[str, object],
    locator: str,
    recipe: ImportRecipe,
    limits: ImportLimits,
) -> dict[str, MetadataValue]:
    metadata: dict[str, MetadataValue] = {}
    for field in recipe.metadata_fields:
        value = row[field]
        if value is not None and not isinstance(value, (str, int, float, bool)):
            raise ImportInputError(
                f"{locator}: metadata field {field!r} must be scalar",
                code="corpus.import.metadata_type",
            )
        if len(str(value)) > limits.max_metadata_characters:
            raise ImportInputError(
                f"{locator}: metadata field {field!r} is too long",
                code="corpus.import.metadata_limit",
            )
        if isinstance(value, str):
            try:
                value.encode()
            except UnicodeEncodeError as error:
                raise ImportInputError(
                    f"{locator}: metadata field {field!r} must be valid UTF-8",
                    code="corpus.import.metadata_encoding",
                ) from error
        if isinstance(value, float) and not math.isfinite(value):
            raise ImportInputError(
                f"{locator}: metadata field {field!r} must be finite",
                code="corpus.import.metadata_finite",
            )
        if type(value) is int and not -(2**63) <= value < 2**63:
            raise ImportInputError(
                f"{locator}: metadata field {field!r} exceeds signed 64-bit range",
                code="corpus.import.metadata_integer_range",
            )
        metadata[field] = value
    return metadata


def _record(
    row: dict[str, object],
    locator: str,
    recipe: ImportRecipe,
    limits: ImportLimits,
) -> ParsedRecord:
    try:
        assert recipe.id_field is not None
        selected = (recipe.id_field, *recipe.text_fields, *recipe.metadata_fields)
        missing = [field for field in selected if field not in row]
        if missing:
            raise ImportInputError(
                f"{locator}: missing field {missing[0]!r}",
                code="corpus.import.field_required",
            )
        identifier = row[recipe.id_field]
        if not is_valid_id(identifier):
            raise ImportInputError(
                f"{locator}: invalid document ID", code="corpus.import.document_id"
            )
        sections_list: list[str] = []
        for field in recipe.text_fields:
            value = row[field]
            if isinstance(value, str):
                sections_list.append(value)
            elif isinstance(value, list) and all(
                isinstance(part, str) for part in value
            ):
                sections_list.extend(value)
            else:
                raise ImportInputError(
                    f"{locator}: text field {field!r} must be a string or list of strings",
                    code="corpus.import.text_type",
                )
        if not 1 <= len(sections_list) <= limits.max_sections:
            raise ImportInputError(
                f"{locator}: too many text sections", code="corpus.import.section_limit"
            )
        typed_sections = tuple(sections_list)
        text = "\n".join(typed_sections)
        if not text or len(text) > limits.max_text_characters:
            raise ImportInputError(
                f"{locator}: source text requires 1 to {limits.max_text_characters} characters",
                code="corpus.import.text_limit",
            )
        try:
            text_sha256 = utf8_sha256(text)
        except UnicodeEncodeError as error:
            raise ImportInputError(
                f"{locator}: text must be valid UTF-8",
                code="corpus.import.text_encoding",
            ) from error
        metadata = _record_metadata(row, locator, recipe, limits)
        return ParsedRecord(
            cast(str, identifier), typed_sections, metadata, locator, text_sha256
        )

    except ImportInputError as error:
        error.issues = tuple(
            {**issue, "loc": (locator, *issue.get("loc", ()))}
            for issue in (error.issues or ({},))
        )
        raise


@contextmanager
def _csv_field_capacity(max_bytes: int) -> Iterator[None]:
    # csv.field_size_limit is process-wide. Serialize our CSV reads while a
    # bounded input temporarily raises the limit, then restore its prior value.
    with _CSV_LIMIT_LOCK:
        previous_limit = csv.field_size_limit()
        csv.field_size_limit(max(previous_limit, max_bytes))
        try:
            yield
        finally:
            csv.field_size_limit(previous_limit)


def _csv_records(
    reader: Any, recipe: ImportRecipe, limits: ImportLimits
) -> tuple[ParsedRecord, ...]:
    header = next(reader)
    if len(header) != len(set(header)):
        raise ImportInputError(
            "CSV header contains duplicate field names",
            code="corpus.import.csv_duplicate_fields",
        )
    if not header or any(not field for field in header):
        raise ImportInputError(
            "CSV header contains an empty field name",
            code="corpus.import.csv_empty_field",
        )
    records: list[ParsedRecord] = []
    seen: dict[str, str] = {}
    for cells in reader:
        locator = f"CSV line {reader.line_num}"
        if len(records) >= limits.max_records:
            raise ImportInputError(
                f"{locator}: exceeds {limits.max_records} records",
                code="corpus.import.record_limit",
            )
        if len(cells) != len(header):
            raise ImportInputError(
                f"{locator}: expected {len(header)} columns, got {len(cells)}",
                code="corpus.import.csv_columns",
            )
        record = _record(dict(zip(header, cells, strict=True)), locator, recipe, limits)
        _append_unique(records, seen, record)
    if not records:
        raise ImportInputError(
            "CSV contains no records", code="corpus.import.csv_empty"
        )
    return tuple(records)


def _parse_csv(
    text: str, recipe: ImportRecipe, limits: ImportLimits
) -> tuple[ParsedRecord, ...]:
    with _csv_field_capacity(limits.max_bytes):
        reader = csv.reader(
            io.StringIO(text, newline=""), delimiter=recipe.csv_delimiter, strict=True
        )
        try:
            return _csv_records(reader, recipe, limits)
        except csv.Error as error:
            raise ImportInputError(
                f"CSV line {reader.line_num}: {error}", code="corpus.import.csv_syntax"
            ) from error
        except StopIteration as error:
            raise ImportInputError(
                "CSV requires a header and records",
                code="corpus.import.csv_header_required",
            ) from error


def _unique_json_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ImportInputError(
                f"JSON object has duplicate key {key!r}",
                code="corpus.import.json_duplicate_keys",
            )
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise ImportInputError(
        f"JSON contains nonstandard number {value}", code="corpus.import.json_number"
    )


def _finite_json_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ImportInputError(
            "JSON contains nonfinite number", code="corpus.import.json_finite"
        )
    return parsed


def _parse_json(
    text: str, recipe: ImportRecipe, limits: ImportLimits
) -> tuple[ParsedRecord, ...]:
    try:
        data = json.loads(
            text,
            object_pairs_hook=_unique_json_keys,
            parse_constant=_reject_json_constant,
            parse_float=_finite_json_float,
        )
    except json.JSONDecodeError as error:
        raise ImportInputError(
            f"JSON line {error.lineno}, column {error.colno}: {error.msg}",
            code="corpus.import.json_syntax",
        ) from error
    except ImportInputError:
        raise
    except (RecursionError, ValueError) as error:
        raise ImportInputError(
            "JSON exceeds supported nesting or numeric limits",
            code="corpus.import.json_complexity",
        ) from error
    if not isinstance(data, list) or not data:
        raise ImportInputError(
            "JSON requires a nonempty array of records",
            code="corpus.import.json_records",
        )
    if len(data) > limits.max_records:
        raise ImportInputError(
            f"JSON exceeds {limits.max_records} records",
            code="corpus.import.record_limit",
        )
    return parse_records(data, recipe, limits, locator_prefix="JSON record")


def parse_records(
    rows: Sequence[Mapping[str, object]],
    recipe: ImportRecipe,
    limits: ImportLimits,
    *,
    locator_prefix: str = "record",
    start_index: int = 1,
) -> tuple[ParsedRecord, ...]:
    """Validate one bounded, already decoded connector page using the file rules."""
    if recipe.format == "text":
        raise ImportInputError(
            "record pages require a CSV or JSON field recipe",
            code="corpus.import.record_recipe",
        )
    if not isinstance(rows, Sequence) or isinstance(rows, (str, bytes)) or not rows:
        raise ImportInputError(
            "record page requires a nonempty sequence", code="corpus.import.record_page"
        )
    if len(rows) > limits.max_records:
        raise ImportInputError(
            f"record page exceeds {limits.max_records} records",
            code="corpus.import.record_limit",
        )
    records: list[ParsedRecord] = []
    seen: dict[str, str] = {}
    selected_bytes = 0
    for index, row in enumerate(rows, start=start_index):
        locator = f"{locator_prefix} {index}"
        if not isinstance(row, Mapping) or any(not isinstance(key, str) for key in row):
            raise ImportInputError(
                f"{locator}: expected an object with string keys",
                code="corpus.import.record_type",
            )
        record = _record(dict(row), locator, recipe, limits)
        selected_bytes += len(record.document_id.encode())
        selected_bytes += sum(len(section.encode()) for section in record.sections)
        selected_bytes += sum(
            len(str(value).encode()) for value in record.metadata.values()
        )
        if selected_bytes > limits.max_bytes:
            raise ImportInputError(
                f"{locator}: selected page content exceeds {limits.max_bytes} bytes",
                code="corpus.import.selected_byte_limit",
            )
        _append_unique(records, seen, record)
    return tuple(records)


def _append_unique(
    records: list[ParsedRecord], seen: dict[str, str], record: ParsedRecord
) -> None:
    previous = seen.get(record.document_id)
    if previous is not None:
        raise ImportInputError(
            f"{record.row_locator}: duplicate document ID {record.document_id!r} "
            f"(first at {previous})",
            code="corpus.import.duplicate_ids",
        )
    seen[record.document_id] = record.row_locator
    records.append(record)


def parse_import_bytes(
    raw: bytes, recipe: ImportRecipe, limits: ImportLimits
) -> ParsedImport:
    """Decode complete input or fail; no partial records escape on error."""
    text = _decode(raw, limits)
    records: tuple[ParsedRecord, ...]
    if recipe.format == "text":
        if not text or len(text) > limits.max_text_characters:
            raise ImportInputError(
                "text input is empty or exceeds text limit",
                code="corpus.import.text_limit",
            )
        assert recipe.document_id is not None
        records = (
            ParsedRecord(
                recipe.document_id, (text,), {}, "text input", utf8_sha256(text)
            ),
        )
    elif recipe.format == "csv":
        records = _parse_csv(text, recipe, limits)
    else:
        records = _parse_json(text, recipe, limits)
    return ParsedImport(hashlib.sha256(raw).hexdigest(), records)
