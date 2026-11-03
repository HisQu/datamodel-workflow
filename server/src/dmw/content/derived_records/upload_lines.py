"""The uploaded file of a `derived_records` output, read line by line (value_kinds.py,
`DerivedRecordsValue`):

    {"format": "dmw-derived-records/1", "kind": "<kind>", "identity": {...}}
    {"document": "<document VersionRef>", "data": "<the record's bytes in base64>"}
    ...

The first line repeats the value's kind and identity, so a file made for other records is
never stored under these. Every other line is one record.
"""

from __future__ import annotations

import base64
import binascii
import json
from typing import TYPE_CHECKING, Annotated, Final, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from dmw.content.derived_records.model import MAXIMUM_RECORD_BYTES, DerivedRecord
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.content.derived_records.model import RecordIdentity

RECORDS_FILE_FORMAT: Final = "dmw-derived-records/1"
_MAXIMUM_DATA_CHARACTERS: Final = (MAXIMUM_RECORD_BYTES + 2) // 3 * 4
_EMPTY: Final = "The records file is empty: its first line must name its records."
_OTHER_RECORDS: Final = "The records file names other records than its output."
_MALFORMED_RECORD: Final = "A record's document or base64 data is malformed."
_MALFORMED_LINE: Final = "A line of the records file is not what its format says."


class _Line(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class _Header(_Line):
    format: Literal["dmw-derived-records/1"]
    kind: str
    identity: dict[str, JsonValue]


class _RecordLine(_Line):
    document: Annotated[str, Field(min_length=1, max_length=200)]
    data: Annotated[str, Field(min_length=1, max_length=_MAXIMUM_DATA_CHARACTERS)]


async def records_in_upload(
    lines: AsyncIterator[bytes], identity: RecordIdentity
) -> AsyncIterator[DerivedRecord]:
    """The records of an uploaded file made for `identity`, in file order. A file whose first
    line names another kind or identity, or any malformed line, fails with `TOOL_FAILED`."""
    header = await anext(lines, None)
    if header is None:
        raise _invalid(_EMPTY, 1)
    named = _parsed(_Header, header, 1)
    if named.kind != identity.kind or named.identity != identity.identity:
        raise _invalid(_OTHER_RECORDS, 1)
    number = 1
    async for raw in lines:
        number += 1
        if not raw.strip():
            continue
        line = _parsed(_RecordLine, raw, number)
        try:
            document = VersionRef.parse(line.document)
            data = base64.b64decode(line.data, validate=True)
        except (DmwError, binascii.Error) as error:
            raise _invalid(_MALFORMED_RECORD, number) from error
        yield DerivedRecord(document=document, data=data)


def _parsed[T: _Line](model: type[T], raw: bytes, number: int) -> T:
    try:
        return model.model_validate(json.loads(raw))
    except (ValueError, ValidationError) as error:
        raise _invalid(_MALFORMED_LINE, number) from error


def _invalid(message: str, line: int) -> DmwError:
    return DmwError(ErrorCode.TOOL_FAILED, message, details={"line": line})
