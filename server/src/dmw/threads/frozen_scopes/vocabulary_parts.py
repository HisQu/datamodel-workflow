"""A reference vocabulary's Turtle as frozen units (TR-B1b-01).

A source unit holds at most `UNIT_BYTES`, and its text must fit a text page as JSON
(`UnitText.fits_a_page`); a vocabulary may be larger than either. So its Turtle is cut into
ordered parts, each one unit named `<artifact version>#part-<n>`, at a line end where one
falls within the bound. A tool joins one artifact's parts in unit order. The cut is a
function of the text and its reference alone, so a read cuts again exactly what the freeze
cut.
"""

from __future__ import annotations

from typing import Final

from dmw.kernel.digests import sha256_digest
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.frozen_scopes.models import UNIT_BYTES, UnitText

PART_MARK: Final = "#part-"


def vocabulary_parts(reference: str, turtle: str) -> tuple[UnitText, ...]:
    """The Turtle's parts as units, which join back to it."""
    body = turtle.encode("utf-8")
    parts: list[UnitText] = []
    start = 0
    while not parts or start < len(body):
        unit = part_unit(reference, len(parts))
        end = _cut(body, start, start + UNIT_BYTES)
        while not (part := _part(unit, body[start:end])).fits_a_page():
            # Control characters grow sixfold as JSON; half a unit always fits a page.
            end = _cut(body, start, start + (end - start) // 2)
        parts.append(part)
        start = end
    return tuple(parts)


def part_unit(reference: str, index: int) -> str:
    """The unit of a vocabulary's part; four digits keep the unit order the part order."""
    return f"{reference}{PART_MARK}{index + 1:04d}"


def part_of(unit: str) -> tuple[str, int]:
    """The artifact version and the part index a unit names."""
    reference, mark, number = unit.rpartition(PART_MARK)
    if not mark or not number.isdigit() or int(number) < 1:
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, "Not a reference vocabulary part.")
    return reference, int(number) - 1


def _cut(body: bytes, start: int, limit: int) -> int:
    """Where a part from `start` ends: the last line end within `limit`, else the last
    character boundary."""
    if limit >= len(body):
        return len(body)
    cut = body.rfind(b"\n", start, limit) + 1
    if cut > start:
        return cut
    cut = limit
    while body[cut] & 0xC0 == 0x80:
        cut -= 1
    return cut


def _part(unit: str, body: bytes) -> UnitText:
    return UnitText(unit=unit, text=body.decode("utf-8"), text_sha256=sha256_digest(body))
