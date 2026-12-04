"""Pre-split segments in the import (Q-31, ingestion IN-5). Pure.

A corpus whose segmentation says `"source": "input"` does not cut its documents: each
imported record carries its own segment tree, in the stored form (D-4), half-open spans
in Unicode code points:

    {"key": "3/57", "text": "Head text.\\n1. First subentry.",
     "segments": {"type": "entry", "ordinal": null, "start": 0, "end": 29, "children": [
       {"type": "head", "ordinal": null, "start": 0, "end": 10, "children": []},
       {"type": "subentry", "ordinal": 1, "start": 11, "end": 29, "children": []}]}}

The tree must fit the text: the top segment has the configuration's
`document_segment_type`, no ordinal, and spans the whole text; every child lies inside its
parent, after its previous sibling, and is not empty; only the first child may go without
an ordinal (the leading child); the others count per type among their siblings from 1, in
text order, as the rule-based segmenter numbers them; the depth stays within
`content.maximum_segment_depth`. A tree is stored exactly as given, so the same input
always gives the same document bytes.

A corpus cut by rules refuses records that carry segments: a later change of its rules
would re-cut them and drop the given tree without anyone noticing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.domain.documents import Segment
from dmw.content.domain.segmentation import SegmentSource, SegmentTypeName
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentPath, SegmentStep

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.corpus.import_input import CorpusImportRecord
    from dmw.content.domain.segmentation import SegmentationConfiguration

_REPORTED_PROBLEMS_MAXIMUM: Final = 20


class InputSegment(BaseModel):
    """One segment of an imported document's own tree, with its children in text order."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    type: SegmentTypeName
    ordinal: int | None = Field(
        default=None,
        ge=1,
        description="Count among siblings of the same type, from 1; null for the document "
        "and for a leading first child.",
    )
    start: int = Field(ge=0, description="First code point of the span.")
    end: int = Field(ge=0, description="Code point after the span's last.")
    children: tuple[InputSegment, ...] = ()

    def to_segment(self) -> Segment:
        return Segment(
            segment_type=self.type,
            ordinal=self.ordinal,
            start=self.start,
            end=self.end,
            children=tuple(child.to_segment() for child in self.children),
        )


@dataclass(frozen=True, slots=True)
class _TreeProblem:
    path: SegmentPath | None
    """`None` for the top segment, which has no path."""
    problem: str


def input_segment_trees(
    records: Sequence[CorpusImportRecord],
    segmentation: SegmentationConfiguration,
    *,
    maximum_segment_depth: int,
) -> Mapping[str, Segment] | None:
    """Each record's checked tree by key, if the corpus takes segments from the input;
    `None` if it cuts them by rules. Raises `CORPUS_IMPORT_INVALID` naming the records
    whose segments are missing, not allowed or do not fit their text."""
    if segmentation.source is SegmentSource.RULES:
        carrying = [record.key for record in records if record.segments is not None]
        if carrying:
            raise DmwError(
                ErrorCode.CORPUS_IMPORT_INVALID,
                f"{len(carrying)} document(s) carry segments, but this corpus cuts its "
                "documents by its rules. Import them without segments, or change the "
                'segmentation to "source": "input".',
                details={"keys": list(carrying[:_REPORTED_PROBLEMS_MAXIMUM])},
            )
        return None
    trees: dict[str, Segment] = {}
    problems: list[JsonValue] = []
    first: tuple[str, _TreeProblem] | None = None
    for record in records:
        if record.segments is None:
            missing = _TreeProblem(None, _MISSING_TREE)
            first = first or (record.key, missing)
            problems.append(_problem_value(record.key, missing))
            continue
        problem = _tree_problem(
            record.segments,
            text_length=len(record.text),
            document_segment_type=segmentation.document_segment_type,
            maximum_segment_depth=maximum_segment_depth,
        )
        if problem is not None:
            first = first or (record.key, problem)
            problems.append(_problem_value(record.key, problem))
            continue
        trees[record.key] = record.segments.to_segment()
    if first is not None:
        # The page shows this sentence: it names a document and what is wrong (F-6).
        key, problem = first
        where = "" if problem.path is None else f" at segment {problem.path}"
        raise DmwError(
            ErrorCode.CORPUS_IMPORT_INVALID,
            f"{len(problems)} document(s) have segments that do not fit their text. "
            f"The first is {key}{where}: {problem.problem}.",
            details={"problems": problems[:_REPORTED_PROBLEMS_MAXIMUM]},
        )
    return trees


_MISSING_TREE: Final = (
    'this corpus takes its segments from the input ("source": "input"), so every document '
    "carries `segments`"
)


def _tree_problem(
    root: InputSegment,
    *,
    text_length: int,
    document_segment_type: str,
    maximum_segment_depth: int,
) -> _TreeProblem | None:
    if root.type != document_segment_type:
        return _TreeProblem(
            None,
            f"the top segment has type '{root.type}'; this corpus's documents are "
            f"'{document_segment_type}'",
        )
    if root.ordinal is not None:
        return _TreeProblem(None, "the top segment has no ordinal")
    if (root.start, root.end) != (0, text_length):
        return _TreeProblem(None, f"the top segment spans the whole text, 0 to {text_length}")
    return _children_problem(root, (), depth=1, maximum_segment_depth=maximum_segment_depth)


def _children_problem(
    parent: InputSegment,
    parent_steps: tuple[SegmentStep, ...],
    *,
    depth: int,
    maximum_segment_depth: int,
) -> _TreeProblem | None:
    if parent.children and depth >= maximum_segment_depth:
        return _TreeProblem(
            SegmentPath(parent_steps) if parent_steps else None,
            f"segments nest deeper than content.maximum_segment_depth = {maximum_segment_depth}",
        )
    previous_end = parent.start
    last_ordinals: dict[str, int] = {}
    for index, child in enumerate(parent.children):
        if child.ordinal is None and index != 0:
            return _TreeProblem(
                SegmentPath((*parent_steps, SegmentStep(child.type, None))),
                "only the first child may have no ordinal",
            )
        steps = (*parent_steps, SegmentStep(child.type, child.ordinal))
        problem = _span_problem(child, parent, previous_end=previous_end, first=index == 0)
        if problem is None and child.ordinal is not None:
            expected = last_ordinals.get(child.type, 0) + 1
            if child.ordinal != expected:
                problem = (
                    f"ordinal {child.ordinal} should be {expected}: ordinals count per type "
                    "among siblings from 1, in text order"
                )
            last_ordinals[child.type] = child.ordinal
        if problem is not None:
            return _TreeProblem(SegmentPath(steps), problem)
        nested = _children_problem(
            child, steps, depth=depth + 1, maximum_segment_depth=maximum_segment_depth
        )
        if nested is not None:
            return nested
        previous_end = child.end
    return None


def _span_problem(
    child: InputSegment, parent: InputSegment, *, previous_end: int, first: bool
) -> str | None:
    if child.start >= child.end:
        return f"the span {child.start} to {child.end} is empty"
    if child.start < previous_end:
        if first:
            return f"starts at {child.start}, before its parent's start {parent.start}"
        return f"starts at {child.start}, before the end {previous_end} of the segment before it"
    if child.end > parent.end:
        return f"ends at {child.end}, after its parent's end {parent.end}"
    return None


def _problem_value(key: str, problem: _TreeProblem) -> JsonValue:
    return {
        "key": key,
        "segment_path": None if problem.path is None else str(problem.path),
        "problem": problem.problem,
    }
