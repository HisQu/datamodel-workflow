"""The gold set and the entry texts it is scored on.

The gold (`gold/*.json`) holds entry keys and expected ontology labels only, copied from
haiu's benchmark (HisQu AI Utilities, Martin Kuric, MIT). The entry texts are Repertorium
Germanicum text, which DMW commits only under `server/seed/rg/rg-derived/`; so they are read at
run time from the haiu workbook the gold names, with the standard library's zip and XML
readers, and never written anywhere.
"""

from __future__ import annotations

import json
import re
import zipfile
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from xml.etree import ElementTree as ET  # a local workbook, not network data

if TYPE_CHECKING:
    from pathlib import Path

_MAIN: Final = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


@dataclass(frozen=True, slots=True)
class GoldEntry:
    entry: str
    subentry: str
    classes: tuple[str, ...]
    properties: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GoldSet:
    workbook: str
    entries: tuple[GoldEntry, ...]
    migrations: dict[str, str]
    """A gold label to the label it means (typos and renames, each with its reason in the file)."""


def load_gold(path: Path) -> GoldSet:
    data = json.loads(path.read_text(encoding="utf-8"))
    return GoldSet(
        workbook=data["workbook"],
        entries=tuple(
            GoldEntry(
                entry=item["entry"],
                subentry=str(item["subentry"]),
                classes=tuple(item["classes"]),
                properties=tuple(item["properties"]),
            )
            for item in data["entries"]
        ),
        migrations={label: change["to"] for label, change in data["migrations"].items()},
    )


@dataclass(frozen=True, slots=True)
class EntryText:
    header: str
    sublemma: str


def read_entry_texts(workbook: Path) -> dict[str, EntryText]:
    """`entry_id` → header and sub-entry, from the workbook's first sheet."""
    with zipfile.ZipFile(workbook) as archive:
        shared = _shared_strings(archive)
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))  # noqa: S314
    rows: list[dict[str, str]] = []
    for row in sheet.iter(f"{_MAIN}row"):
        cells: dict[str, str] = {}
        for cell in row.iter(f"{_MAIN}c"):
            column = re.sub(r"\d", "", cell.get("r", ""))
            value = cell.find(f"{_MAIN}v")
            inline = cell.find(f"{_MAIN}is")
            if cell.get("t") == "s" and value is not None and value.text is not None:
                cells[column] = shared[int(value.text)]
            elif inline is not None:
                cells[column] = "".join(t.text or "" for t in inline.iter(f"{_MAIN}t"))
            elif value is not None and value.text is not None:
                cells[column] = value.text
        rows.append(cells)
    header = rows[0]
    by_name = {name: column for column, name in header.items()}
    texts: dict[str, EntryText] = {}
    for cells in rows[1:]:
        entry = cells.get(by_name["entry_id"], "")
        if entry:
            texts[entry] = EntryText(
                header=cells.get(by_name["Header"], ""),
                sublemma=cells.get(by_name["Sublemma"], ""),
            )
    return texts


def _shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))  # noqa: S314
    return [
        "".join(t.text or "" for t in item.iter(f"{_MAIN}t")) for item in root.iter(f"{_MAIN}si")
    ]
