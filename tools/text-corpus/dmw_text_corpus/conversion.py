"""A folder (or one file) of text documents into DMW's corpus import: the files in path
order, one at a time, each read, cut into documents and written as JSON Lines records
`{key, text, metadata, segments}` (content D-7), with the findings beside them.

    <output directory>/documents.jsonl   the import records, one per line
    <output directory>/segmentation.json the corpus's segmentation: from the input
    <output directory>/findings.md       the findings, for the person checking them

The same files, rules and converter version give the same bytes (`output.py`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw_text_corpus.documents import file_documents
from dmw_text_corpus.findings import FileSummary, FindingCode, Findings
from dmw_text_corpus.output import file_sha256, json_line_bytes
from dmw_text_corpus.reading import read_file

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from typing import BinaryIO

    from dmw_text_corpus.rules import SegmentationRules

DOCUMENTS_FILE_NAME: Final = "documents.jsonl"
SEGMENTATION_FILE_NAME: Final = "segmentation.json"
FINDINGS_FILE_NAME: Final = "findings.md"
MAXIMUM_DOCUMENT_CHARACTERS: Final = 1_000_000
"""The server's default `content.maximum_document_characters` (a test compares them)."""


def input_segmentation(rules: SegmentationRules) -> dict[str, object]:
    """The corpus's `dmw-segmentation/1`: every document brings its own tree (Q-31)."""
    return {
        "document_segment_type": rules.document_segment_type,
        "format": "dmw-segmentation/1",
        "rules": {},
        "source": "input",
    }


def source_files(source: Path) -> list[tuple[str, Path]]:
    """`source` itself if it is a file, else every file under it that is not hidden, by
    relative path with `/`, in path order. Links are not followed out of the folder."""
    if source.is_file():
        return [(source.name, source)]
    root = source.resolve()
    found: list[tuple[str, Path]] = []
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if any(part.startswith(".") for part in relative.parts) or not path.is_file():
            continue
        if not path.resolve().is_relative_to(root):
            continue
        found.append((relative.as_posix(), path))
    return found


def convert(
    source: Path,
    rules: SegmentationRules,
    documents_file: Path,
    *,
    progress: Callable[[int, int], None] | None = None,
) -> Findings:
    """Convert every file of `source` into `documents_file`, one file in memory at a time;
    the findings, with the number of documents written. `progress` hears the files done of
    all, first with none done and then after each file, so a caller can show how far it is."""
    findings = Findings(rules)
    seen_texts: dict[str, str] = {}
    files = source_files(source)
    if progress is not None:
        progress(0, len(files))
    with documents_file.open("wb") as written:
        for done, (relative_path, path) in enumerate(files, start=1):
            suffix = path.suffix.lower()
            if suffix not in rules.file_suffixes:
                findings.add(FindingCode.FILE_SKIPPED, relative_path, f"suffix {suffix or 'none'}")
            else:
                _convert_file(relative_path, path, findings, seen_texts, written)
            if progress is not None:
                progress(done, len(files))
    return findings


def _convert_file(
    relative_path: str,
    path: Path,
    findings: Findings,
    seen_texts: dict[str, str],
    written: BinaryIO,
) -> None:
    try:
        format_name, read = read_file(path)
    except Exception as error:  # noqa: BLE001 - any reader failure is one file's finding
        findings.add(FindingCode.FILE_UNREADABLE, relative_path, f"{type(error).__name__}: {error}")
        return
    summary = FileSummary(relative_path, format_name, pages=len(read.page_starts))
    findings.files.append(summary)
    for note in read.notes:
        findings.add(FindingCode.READER_NOTE, relative_path, note)
    if read.empty_pages and len(read.empty_pages) < len(read.page_starts):
        pages = ", ".join(str(page) for page in read.empty_pages)
        findings.add(FindingCode.PAGES_WITHOUT_TEXT, relative_path, f"pages {pages}")
    if not read.text:
        findings.add(FindingCode.FILE_WITHOUT_TEXT, relative_path)
        return
    cut = file_documents(relative_path, format_name, file_sha256(path), read, findings.rules)
    for note in cut.notes:
        findings.add(FindingCode.RULES_DID_NOT_FIT, relative_path, note)
    for document in cut.documents:
        if len(document.text) > MAXIMUM_DOCUMENT_CHARACTERS:
            detail = f"{len(document.text)} characters"
            findings.add(FindingCode.DOCUMENT_TOO_LONG, document.key, detail)
            continue
        text_digest = document.metadata["text_sha256"]
        if text_digest in seen_texts:
            detail = f"same text as {seen_texts[text_digest]}"
            findings.add(FindingCode.DUPLICATE_TEXT, document.key, detail)
        seen_texts.setdefault(text_digest, document.key)
        findings.add_tree(document.key, document.segments)
        summary.documents += 1
        summary.characters += len(document.text)
        written.write(json_line_bytes(document.record()))
