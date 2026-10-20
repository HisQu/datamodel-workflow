"""One read file as DMW documents: the body cut off its boilerplate, split into documents
by the rules, each with its key, metadata and segment tree. Pure.

Keys are stable: the file's path in the folder (`plays/hamlet.txt`), or for a file split
into several documents that path and the document's number (`plays/hamlet.txt/3`, `/0` for
text before the first boundary). Metadata, all text as DMW stores it: `file`, `format`,
`title`, `source_sha256` (the file's bytes), `text_sha256` (the document's text),
`converter`, and where known `language` and `pages` (the page map the web app reads).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw_text_corpus import __version__
from dmw_text_corpus.rules import SplitKind
from dmw_text_corpus.splitting import (
    TreeBuilder,
    boundaries,
    document_tree,
    page_map,
    parts,
    trimmed,
)

if TYPE_CHECKING:
    from dmw_text_corpus.reading import ReadFile
    from dmw_text_corpus.rules import SegmentationRules
    from dmw_text_corpus.splitting import NumberedSegment, Span

CONVERTER: Final = f"dmw-text-corpus {__version__}"
TITLE_MAXIMUM_CHARACTERS: Final = 200


@dataclass(frozen=True, slots=True)
class Document:
    key: str
    text: str
    metadata: dict[str, str]
    segments: NumberedSegment

    def record(self) -> dict[str, object]:
        """The import record (content D-7)."""
        return {
            "key": self.key,
            "metadata": self.metadata,
            "segments": self.segments.value(),
            "text": self.text,
        }


@dataclass(frozen=True, slots=True)
class FileDocuments:
    documents: tuple[Document, ...]
    notes: tuple[str, ...]
    """Where the rules did not fit the file, for the findings."""


def file_documents(
    relative_path: str,
    format_name: str,
    source_sha256: str,
    read: ReadFile,
    rules: SegmentationRules,
) -> FileDocuments:
    text = read.text
    body, notes = _body(text, rules)
    if body is None:
        return FileDocuments((), (*notes, "no text left after the body bounds"))
    rule = rules.documents
    found = boundaries(rule.split, text, body, read.page_starts)
    pieces: list[tuple[str, Span, int | None, str | None]]
    if not found:
        if rule.split.kind is not SplitKind.FILE:
            notes = (*notes, f"no {rule.split.kind.value} boundary; the file is one document")
        pieces = [(relative_path, body, None, read.title)]
    else:
        leading, cut = parts(text, body, found)
        pieces = [
            (f"{relative_path}/{number}", span, boundary.heading_end, None)
            for number, (span, boundary) in enumerate(cut, start=1)
        ]
        if leading is not None and rule.keep_text_before_first:
            pieces.insert(0, (f"{relative_path}/0", leading, None, None))
    builder = TreeBuilder(text, rules.levels, read.page_starts)
    documents = []
    for key, span, heading_end, title in pieces:
        document_text = text[span[0] : span[1]]
        metadata = {
            "converter": CONVERTER,
            "file": relative_path,
            "format": format_name,
            "source_sha256": source_sha256,
            "text_sha256": hashlib.sha256(document_text.encode("utf-8")).hexdigest(),
            "title": title or _first_line(document_text),
        }
        if read.language is not None:
            metadata["language"] = read.language
        pages = page_map(read.page_starts, span)
        if pages:
            metadata["pages"] = json.dumps(pages, separators=(",", ":"))
        children = builder.headed(span, heading_end, rule.heading_segment_type, 0)
        documents.append(
            Document(
                key=key,
                text=document_text,
                metadata=metadata,
                segments=document_tree(rules.document_segment_type, span, children),
            )
        )
    return FileDocuments(tuple(documents), notes)


def _body(text: str, rules: SegmentationRules) -> tuple[Span | None, tuple[str, ...]]:
    start, end = 0, len(text)
    notes: list[str] = []
    if rules.body.starts_after is not None:
        match = rules.body.starts_after.search(text)
        if match is None:
            notes.append("body.starts_after not found; the text starts at the beginning")
        else:
            start = match.end()
    if rules.body.ends_before is not None:
        match = rules.body.ends_before.search(text, start)
        if match is None:
            notes.append("body.ends_before not found; the text runs to the end")
        else:
            end = match.start()
    return trimmed(text, start, end), tuple(notes)


def _first_line(text: str) -> str:
    line = text.split("\n", 1)[0].lstrip("#").strip()
    return line[:TITLE_MAXIMUM_CHARACTERS]
