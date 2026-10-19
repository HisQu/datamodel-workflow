"""The PDF outline (bookmarks): each entry's level, title, and target page and position.

A bookmark points at a destination, given directly (`/Dest`) or by a GoTo action (`/A`),
either as an array `[page /XYZ left top zoom]` (or `/FitH top`, `/FitBH top`, `/Fit`…)
or as a name looked up in the document's named destinations. The page is a reference to a
page object, or a 0-based page index. `top` is turned into a distance from the page's top,
as pdfplumber measures lines.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pdfminer.pdftypes import PDFObjRef, resolve1
from pdfminer.psparser import PSLiteral
from pdfminer.utils import decode_text

from dmw_ar.reading.model import OutlineEntry

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pdfminer.pdfdocument import PDFDocument

_TOP_POSITION_BY_FIT: Final = {"XYZ": 3, "FitH": 2, "FitBH": 2}
"""Index of the `top` operand in a destination array, per fit type."""


def read_outline(
    document: PDFDocument,
    page_numbers_by_object_id: Mapping[int, int],
    page_tops: Mapping[int, float],
) -> tuple[OutlineEntry, ...]:
    """Raises `PDFNoOutlines` if the PDF has no outline."""
    entries: list[OutlineEntry] = []
    for order, (level, title, destination, action, _) in enumerate(document.get_outlines()):
        target = _destination_array(document, destination, action)
        page_number = None if target is None else _page_number(target, page_numbers_by_object_id)
        top = None
        if target is not None and page_number is not None:
            top = _top(target, page_tops[page_number])
        entries.append(
            OutlineEntry(
                order=order,
                level=int(level),
                title=title if isinstance(title, str) else decode_text(bytes(title)),
                page_number=page_number,
                top=top,
            )
        )
    return tuple(entries)


def _destination_array(
    document: PDFDocument, destination: object, action: object
) -> list[object] | None:
    if destination is None:
        action_value = resolve1(action)
        if isinstance(action_value, dict) and _name(action_value.get("S")) == "GoTo":
            destination = action_value.get("D")
    value = resolve1(destination)
    if isinstance(value, bytes | str | PSLiteral):
        name = value.name if isinstance(value, PSLiteral) else value
        try:
            value = resolve1(document.get_dest(name))
        except (KeyError, ValueError, TypeError):
            return None
    if isinstance(value, dict):
        value = resolve1(value.get("D"))
    if isinstance(value, list) and value:
        return list(value)
    return None


def _page_number(target: list[object], page_numbers_by_object_id: Mapping[int, int]) -> int | None:
    page = target[0]
    if isinstance(page, PDFObjRef):
        return page_numbers_by_object_id.get(page.objid)
    if isinstance(page, int) and page + 1 in page_numbers_by_object_id.values():
        return page + 1
    return None


def _top(target: list[object], mediabox_top: float) -> float | None:
    fit = _name(target[1]) if len(target) > 1 else None
    position = _TOP_POSITION_BY_FIT.get(fit or "")
    if position is None or len(target) <= position:
        return None
    value = resolve1(target[position])
    if isinstance(value, int | float) and not isinstance(value, bool):
        return max(mediabox_top - float(value), 0.0)
    return None


def _name(value: object) -> str | None:
    value = resolve1(value)
    if isinstance(value, PSLiteral):
        name = value.name
        return name.decode("latin-1") if isinstance(name, bytes) else str(name)
    return None
