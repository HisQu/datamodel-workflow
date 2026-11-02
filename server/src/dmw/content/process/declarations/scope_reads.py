"""What a source scope reads, at any depth: the entries the Run was started on, or the bound
corpus. A step's declarations ask it which bindings the step takes (`step_declarations.py`).
Pure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.corpus.source_scopes import (
    CorpusScope,
    DocumentsScope,
    ExceptScope,
    IntersectionScope,
    MetadataScope,
    SegmentRefsScope,
    SegmentsScope,
    SelectionScope,
    UnionScope,
    WithoutRecordsScope,
)

if TYPE_CHECKING:
    from dmw.content.corpus.source_scopes import SourceScope


def reads_selection(scope: SourceScope) -> bool:  # noqa: PLR0911 - one closed scope form per branch
    """Whether the scope reads the entries the Run was started on, at any depth."""
    match scope:
        case SelectionScope():
            return True
        case SegmentsScope():
            return reads_selection(scope.segments.within)
        case UnionScope():
            return any(reads_selection(part) for part in scope.union)
        case IntersectionScope():
            return any(reads_selection(part) for part in scope.intersection)
        case ExceptScope():
            return any(reads_selection(part) for part in scope.except_)
        case WithoutRecordsScope():
            return reads_selection(scope.without_records.within)
        case _:
            return False


def reads_corpus(scope: SourceScope) -> bool:
    match scope:
        case (
            CorpusScope()
            | SelectionScope()
            | DocumentsScope()
            | MetadataScope()
            | SegmentsScope()
            | SegmentRefsScope()
        ):
            return True
        case UnionScope():
            return any(reads_corpus(part) for part in scope.union)
        case IntersectionScope():
            return any(reads_corpus(part) for part in scope.intersection)
        case ExceptScope():
            return any(reads_corpus(part) for part in scope.except_)
        case WithoutRecordsScope():
            return reads_corpus(scope.without_records.within)
        case _:
            return False
