"""A reference vocabulary's Turtle as frozen units (TR-B1b-01).

A source unit holds at most `UNIT_BYTES`, and a vocabulary may be larger. So its Turtle is
cut into ordered parts, each one unit named `<artifact version>#part-<n>`, at a line end
where one falls within the bound. A tool joins one artifact's parts in unit order. The cut
is a function of the text alone, so a read cuts again exactly what the freeze cut.
"""

from __future__ import annotations

from typing import Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.frozen_scopes.models import UNIT_BYTES

PART_MARK: Final = "#part-"


def turtle_parts(turtle: str) -> tuple[str, ...]:
    """The Turtle in parts of at most `UNIT_BYTES` UTF-8 bytes, which join back to it."""
    body = turtle.encode("utf-8")
    parts: list[str] = []
    start = 0
    while len(body) - start > UNIT_BYTES:
        end = start + UNIT_BYTES
        cut = body.rfind(b"\n", start, end) + 1
        if cut <= start:
            # One line longer than a unit: cut at a character boundary.
            cut = end
            while body[cut] & 0xC0 == 0x80:
                cut -= 1
        parts.append(body[start:cut].decode("utf-8"))
        start = cut
    parts.append(body[start:].decode("utf-8"))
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
