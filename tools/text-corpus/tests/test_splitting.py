"""Segment trees from the rules: headings nest and skip, paragraphs, patterns, pages; every
tree passes the server's own check."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from dmw_text_corpus.conversion import input_segmentation
from dmw_text_corpus.documents import file_documents
from dmw_text_corpus.output import json_line_bytes
from dmw_text_corpus.reading import ReadFile
from dmw_text_corpus.rules import default_rules_value, rules_from_value
from tests.server_checks import server_accepts

if TYPE_CHECKING:
    from dmw_text_corpus.documents import Document
    from dmw_text_corpus.rules import SegmentationRules
    from dmw_text_corpus.splitting import NumberedSegment

ESSAY = """# Of Gardens

A short opening.

## Planting

Sow in spring.

Water often.

## Harvest

Pick in autumn.
"""


def _documents(
    text: str, rules: SegmentationRules, page_starts: tuple[int, ...] = ()
) -> tuple[Document, ...]:
    read = ReadFile(text=text.strip(), page_starts=page_starts)
    documents = file_documents("folder/file.md", "md", "0" * 64, read, rules).documents
    lines = b"".join(json_line_bytes(document.record()) for document in documents)
    server_accepts(lines, input_segmentation(rules))
    return documents


def _paths(tree: NumberedSegment, text: str, prefix: str = "") -> list[str]:
    found: list[str] = []
    for child in tree.children:
        path = f"{prefix}/{child.step()}" if prefix else child.step()
        found.append(f"{path} {text[child.start : child.end][:12]!r}")
        found.extend(_paths(child, text, path))
    return found


def _rules(**changes: object) -> SegmentationRules:
    value = default_rules_value()
    assert isinstance(value, dict)
    return rules_from_value({**value, **changes})


def test_headings_nest_and_paragraphs_fill_them() -> None:
    (document,) = _documents(ESSAY, _rules())
    assert document.key == "folder/file.md"
    assert document.metadata["title"] == "Of Gardens"
    assert _paths(document.segments, document.text) == [
        "section.1 '# Of Gardens'",
        "section.1/heading '# Of Gardens'",
        "section.1/paragraph.1 'A short open'",
        "section.1/subsection.1 '## Planting\\n'",
        "section.1/subsection.1/heading '## Planting'",
        "section.1/subsection.1/paragraph.1 'Sow in sprin'",
        "section.1/subsection.1/paragraph.2 'Water often.'",
        "section.1/subsection.2 '## Harvest\\n\\n'",
        "section.1/subsection.2/heading '## Harvest'",
        "section.1/subsection.2/paragraph.1 'Pick in autu'",
    ]


def test_a_text_without_headings_goes_straight_to_its_paragraphs() -> None:
    (document,) = _documents("One.\n\nTwo\nlines.\n\nThree.", _rules())
    assert _paths(document.segments, document.text) == [
        "paragraph.1 'One.'",
        "paragraph.2 'Two\\nlines.'",
        "paragraph.3 'Three.'",
    ]


def test_numbered_entries_become_documents_by_a_pattern() -> None:
    rules = _rules(
        documents={
            "split": "pattern",
            "pattern": r"^(?P<start>\d+)\. ",
            "keep_text_before_first": False,
        },
        levels=[
            {
                "segment_type": "petition",
                "split": "pattern",
                "pattern": r"(?:^|\s)(?P<start>\d+[a-z]?\))",
                "leading_segment_type": "head",
            }
        ],
    )
    text = (
        "Register, vol. 1\n\n1. Anna Example cler. 1a) prov. de par. 1b) disp.\n2. Otto Muster mon."
    )
    first, second = _documents(text, rules)
    assert (first.key, second.key) == ("folder/file.md/1", "folder/file.md/2")
    assert _paths(first.segments, first.text) == [
        "head '1. Anna Exam'",
        "petition.1 '1a) prov. de'",
        "petition.2 '1b) disp.'",
    ]
    assert second.segments.children == ()


def test_pages_cut_documents_and_give_the_page_map() -> None:
    page_two = len("Page one text.\n\n")
    rules = _rules(
        levels=[
            {"segment_type": "page", "split": "pages"},
            {"segment_type": "paragraph", "split": "paragraphs"},
        ]
    )
    (document,) = _documents("Page one text.\n\nPage two\ntext.", rules, (0, page_two))
    assert json.loads(document.metadata["pages"]) == [[1, "", 0], [2, "", page_two]]
    assert _paths(document.segments, document.text) == [
        "page.1 'Page one tex'",
        "page.1/paragraph.1 'Page one tex'",
        "page.2 'Page two\\ntex'",
        "page.2/paragraph.1 'Page two\\ntex'",
    ]


def test_body_bounds_cut_boilerplate_and_headings_make_documents() -> None:
    rules = _rules(
        body={"starts_after": r"^\*\*\* START.*$", "ends_before": r"^\*\*\* END"},
        documents={"split": "headings", "heading_level": 2, "heading_segment_type": "title"},
        levels=[{"segment_type": "paragraph", "split": "paragraphs"}],
    )
    text = "Licence\n*** START OF IT\nFront.\n\n## One\n\nA.\n\n## Two\n\nB.\n*** END\nLicence"
    front, one, two = _documents(text, rules)
    assert [front.key, one.key, two.key] == [
        "folder/file.md/0",
        "folder/file.md/1",
        "folder/file.md/2",
    ]
    assert front.text == "Front."
    assert two.text == "## Two\n\nB."
    assert _paths(two.segments, two.text) == ["title '## Two'", "paragraph.1 'B.'"]
