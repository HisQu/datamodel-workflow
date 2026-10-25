"""Pure, exact source comparisons. No repositories or anchor policy.

Paths identify segments; UTF-8 SHA-256 identifies their text, independently of the
document blob. Equal text at a shifted span remains unchanged. The document root
has its own comparison, since it cannot be named by a SegmentPath.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.kernel.digests import sha256_digest
from dmw.kernel.refs import SegmentPath, SegmentRef

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.domain.documents import DocumentVersion, Segment
    from dmw.kernel.refs import SegmentStep, VersionRef


class SegmentChangeKind(StrEnum):
    ADDED = "added"
    MODIFIED = "modified"
    REMOVED = "removed"
    UNCHANGED = "unchanged"


@dataclass(frozen=True, slots=True)
class ChangeCounts:
    added: int
    modified: int
    removed: int
    unchanged: int

    @classmethod
    def of(cls, kinds: Iterable[str], *, unchanged: int = 0) -> ChangeCounts:
        counts = Counter(kinds)
        return cls(
            counts["added"], counts["modified"], counts["removed"], counts["unchanged"] + unchanged
        )

    @property
    def total(self) -> int:
        return self.added + self.modified + self.removed + self.unchanged


@dataclass(frozen=True, slots=True)
class TextSnapshot:
    reference: VersionRef | SegmentRef
    start: int
    end: int
    text_sha256: str


@dataclass(frozen=True, slots=True)
class SegmentTextChange:
    path: SegmentPath | None
    """None is the whole document, which has a VersionRef, never a root SegmentRef."""
    change: SegmentChangeKind
    old: TextSnapshot | None
    new: TextSnapshot | None


@dataclass(frozen=True, slots=True)
class DocumentSegmentComparison:
    document_text: SegmentTextChange
    segments: tuple[SegmentTextChange, ...]

    @property
    def counts(self) -> ChangeCounts:
        return ChangeCounts.of(change.change for change in self.segments)


def compare_document_segments(
    old: DocumentVersion | None,
    new: DocumentVersion | None,
) -> DocumentSegmentComparison:
    """Compare every descendant by path; retain exact refs and document-relative spans."""
    if old is None and new is None:
        message = "A comparison needs at least one document."
        raise ValueError(message)
    if old is not None and new is not None and old.reference.item_id != new.reference.item_id:
        message = "A comparison must name the same item on both sides."
        raise ValueError(message)
    old_segments, new_segments = _segments(old), _segments(new)
    # New text order, then removed paths in their old text order. No lexical ordinal sort.
    paths = [*new_segments, *(path for path in old_segments if path not in new_segments)]
    return DocumentSegmentComparison(
        document_text=_compare(
            old,
            new,
            None,
            (
                old.document.root_segment if old is not None else None,
                new.document.root_segment if new is not None else None,
            ),
        ),
        segments=tuple(
            _compare(old, new, path, (old_segments.get(path), new_segments.get(path)))
            for path in paths
        ),
    )


def _segments(version: DocumentVersion | None) -> dict[SegmentPath, Segment]:
    if version is None:
        return {}
    result: dict[SegmentPath, Segment] = {}
    pending: list[tuple[tuple[SegmentStep, ...], Segment]] = [((), version.document.root_segment)]
    while pending:
        prefix, segment = pending.pop()
        pending.extend(((*prefix, child.step), child) for child in reversed(segment.children))
        if prefix:
            result[SegmentPath(prefix)] = segment
    return result


def segment_text(version: DocumentVersion | None, path: SegmentPath | None) -> str:
    segment = _segment(version, path)
    return version.document.text_of(segment) if version is not None and segment is not None else ""


def _segment(version: DocumentVersion | None, path: SegmentPath | None) -> Segment | None:
    if version is None:
        return None
    root = version.document.root_segment
    return root if path is None else root.descendant(path)


def _snapshot(
    version: DocumentVersion | None,
    path: SegmentPath | None,
    segment: Segment | None,
) -> TextSnapshot | None:
    if version is None or segment is None:
        return None
    reference = version.reference if path is None else SegmentRef(version.reference, path)
    digest = sha256_digest(version.document.text_of(segment).encode("utf-8"))
    return TextSnapshot(reference, segment.start, segment.end, digest)


def _compare(
    old: DocumentVersion | None,
    new: DocumentVersion | None,
    path: SegmentPath | None,
    segments: tuple[Segment | None, Segment | None],
) -> SegmentTextChange:
    before, after = _snapshot(old, path, segments[0]), _snapshot(new, path, segments[1])
    if before is None:
        kind = SegmentChangeKind.ADDED
    elif after is None:
        kind = SegmentChangeKind.REMOVED
    elif (
        old is not None
        and new is not None
        and segments[0] is not None
        and segments[1] is not None
        and old.document.text_of(segments[0]) == new.document.text_of(segments[1])
    ):
        kind = SegmentChangeKind.UNCHANGED
    else:
        kind = SegmentChangeKind.MODIFIED
    return SegmentTextChange(path, kind, before, after)


@dataclass(frozen=True, slots=True)
class TextReplacement:
    """An exact single-splice diff. The service pages its replacement sides.

    Keep the common prefix and suffix; replace the middle. This deliberately avoids
    quadratic matching on repetitive input. Offsets/counts are Unicode code points
    relative to the segment. Input document limits bound the replacement strings.
    """

    prefix_characters: int
    suffix_characters: int
    removed_characters: int
    added_characters: int
    removed: str
    added: str


def text_replacement(old: str, new: str) -> TextReplacement:
    """Linear time, exact even for Unicode and missing final newlines; no paging or I/O."""
    prefix = 0
    shortest = min(len(old), len(new))
    while prefix < shortest and old[prefix] == new[prefix]:
        prefix += 1
    suffix = 0
    while suffix < shortest - prefix and old[len(old) - suffix - 1] == new[len(new) - suffix - 1]:
        suffix += 1
    removed_count = len(old) - prefix - suffix
    added_count = len(new) - prefix - suffix
    return TextReplacement(
        prefix,
        suffix,
        removed_count,
        added_count,
        old[prefix : prefix + removed_count],
        new[prefix : prefix + added_count],
    )
