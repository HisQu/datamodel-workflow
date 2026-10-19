"""Command line: summarise a conversion for a person, as Markdown on standard output.

    uv run python -m dmw_ar.summary --conversion-directory <output> [--examples 3]

Per report: pages, documents, characters, tables, headings and segments, findings, the
chapters, and a few paragraphs or table rows that mention intangible assets, each with its
document, segment path and page (found through the `pages` map, as the Sources view will).
Local use only: the excerpts are quotations from the reports and must not be published.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from bisect import bisect_right
from pathlib import Path
from typing import Final, TypedDict

from dmw_ar.conversion_output import open_conversion


class SegmentJson(TypedDict):
    type: str
    ordinal: int | None
    start: int
    end: int
    children: list[SegmentJson]


class DocumentJson(TypedDict):
    key: str
    text: str
    metadata: dict[str, str]


INTANGIBLE_TERMS: Final = re.compile(
    r"Geschäfts- oder Firmenwert|Goodwill|immaterielle[nr]? Vermögenswert|Markenrecht|"
    r"Patent|Kundenbeziehung|Entwicklungskosten|selbst erstellte Software|Lizenz",
    re.IGNORECASE,
)
_EXCERPT_CHARACTERS: Final = 240
_LEAF_TYPES: Final = frozenset({"paragraph", "row", "item", "footnote", "aside"})
_PART_TYPE_ORDER: Final = {
    "notes": 0,
    "management_report": 1,
    "primary_statements": 2,
    "sustainability_statement": 3,
}


def summarise(directory: Path, examples_per_report: int) -> str:
    conversion = open_conversion(directory)
    manifest = json.loads((directory / "manifest.json").read_bytes())
    lines = ["# Conversion summary", ""]
    by_id = {report["id"]: report for report in manifest["reports"]}
    for output in conversion.reports:
        report = by_id[output.report_id]
        counts = report["counts"]
        lines += [
            f"## {output.report_id}",
            "",
            f"- {counts['pages']} pages, outline depth {counts['outline_depth']}, "
            f"{counts['documents']} documents ({counts['documents_excluded']} sections excluded), "
            f"{counts['characters']:,} characters",
            f"- headings: {counts['headings_from_bookmarks']} from bookmarks, "
            f"{counts['headings_from_bookmark_titles']} from bookmark titles, "
            f"{counts['headings_from_layout']} from fonts; {counts['tables']} tables; "
            f"{counts['multi_column_pages']} pages with columns",
            "- segments: "
            + ", ".join(
                f"{name.removeprefix('segments_')} {value:,}"
                for name, value in sorted(counts.items())
                if name.startswith("segments_")
            ),
            "- findings: "
            + ", ".join(f"{code} {count}" for code, count in report["findings_by_code"].items()),
            "",
        ]
        records: list[DocumentJson] = [json.loads(line) for line in output.documents.lines()]
        trees: list[SegmentJson] = [
            json.loads(line)["segments"] for line in output.segments.lines()
        ]
        lines.append(
            "Chapters: "
            + "; ".join(
                f"`{record['key'].split('/', 1)[1]}` {record['metadata']['section']}"
                for record in records[1:]
            )
        )
        lines += ["", "Intangibles:", ""]
        lines += _examples(records, trees, examples_per_report)
        lines.append("")
    return "\n".join(lines)


def _examples(records: list[DocumentJson], trees: list[SegmentJson], wanted: int) -> list[str]:
    """One passage per part type, in `_PART_TYPE_ORDER`: the first leaf that mentions an
    intangible and is not a line of a table of contents (dot leaders)."""
    found: list[str] = []
    pairs = sorted(
        zip(records[1:], trees[1:], strict=True),
        key=lambda pair: _PART_TYPE_ORDER.get(pair[0]["metadata"]["part_type"], 99),
    )
    seen_types: set[str] = set()
    for record, tree in pairs:
        metadata = record["metadata"]
        part_type = metadata["part_type"]
        if part_type in seen_types or part_type not in _PART_TYPE_ORDER:
            continue
        for path, start, end in _leaves(tree):
            text = record["text"][start:end]
            if not INTANGIBLE_TERMS.search(text) or "....." in text:
                continue
            pages = json.loads(metadata["pages"])
            offsets = [offset for _, _, offset in pages]
            pdf_page, printed, _ = pages[max(bisect_right(offsets, start) - 1, 0)]
            excerpt = (
                text if len(text) <= _EXCERPT_CHARACTERS else text[:_EXCERPT_CHARACTERS] + " …"
            )
            found.append(
                f"- `{record['key']}` `{path}`, p. {printed or '?'} (PDF {pdf_page}), "
                f"{part_type}: {excerpt}"
            )
            seen_types.add(part_type)
            break
        if len(found) >= wanted:
            break
    return found or ["- (none found)"]


def _leaves(node: SegmentJson, path: str = "") -> list[tuple[str, int, int]]:
    found: list[tuple[str, int, int]] = []
    for child in node["children"]:
        name = child["type"] if child["ordinal"] is None else f"{child['type']}.{child['ordinal']}"
        child_path = f"{path}/{name}" if path else name
        if child["type"] in _LEAF_TYPES:
            found.append((child_path, child["start"], child["end"]))
        found.extend(_leaves(child, child_path))
    return found


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarise a conversion as Markdown.")
    parser.add_argument("--conversion-directory", type=Path, required=True)
    parser.add_argument("--examples", type=int, default=3)
    parsed = parser.parse_args(arguments)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stdout.write(summarise(parsed.conversion_directory, parsed.examples) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
