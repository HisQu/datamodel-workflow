"""The annotation submission checker shared by agent and human admission (W-6)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.domain.turn_entries import Annotation
from dmw.threads.services.output_checks.span_anchoring import anchor_span

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content.public.corpus import CorpusDocument
    from dmw.kernel.refs import SegmentRef, VersionRef
    from dmw.threads.services.output_checks.selection_anchoring import SelectionAnchors


@dataclass(frozen=True, slots=True)
class AnnotationDraft:
    """What an agent submits: a quote and its occurrence, never offsets."""

    segment_path: str
    quote: str
    occurrence: int
    label: str
    note: str
    document: str | None = None


def anchor_annotations(  # noqa: PLR0913 - legacy helper with the selected-source resolver
    document: CorpusDocument,
    reference: VersionRef,
    drafts: Sequence[AnnotationDraft],
    labels: frozenset[str],
    *,
    scope: SegmentRef | None = None,
    sources: SelectionAnchors | None = None,
) -> tuple[list[Annotation], list[JsonValue]]:
    annotations: list[Annotation] = []
    problems: list[JsonValue] = []
    seen: set[tuple[str, int, int, str]] = set()
    for index, draft in enumerate(drafts):
        reason = _problem_of(draft, labels)
        if reason is None:
            anchored = (
                sources.anchor(
                    document=draft.document,
                    segment_path=draft.segment_path,
                    quote=draft.quote,
                    occurrence=draft.occurrence,
                )
                if sources is not None
                else anchor_span(
                    document,
                    reference,
                    segment_path=draft.segment_path,
                    quote=draft.quote,
                    occurrence=draft.occurrence,
                    scope=scope,
                )
            )
            if isinstance(anchored, str):
                reason = anchored
            elif (
                anchored.segment.partition("#")[0],
                anchored.start,
                anchored.end,
                draft.label,
            ) in seen:
                reason = "The same span already has this label."
            else:
                seen.add(
                    (anchored.segment.partition("#")[0], anchored.start, anchored.end, draft.label)
                )
                annotations.append(
                    Annotation(
                        segment=anchored.segment,
                        start=anchored.start,
                        end=anchored.end,
                        quote=draft.quote,
                        label=draft.label,
                        note=draft.note,
                    )
                )
        if reason is not None:
            problems.append({"index": index, "reason": reason})
    return annotations, problems


def _problem_of(draft: AnnotationDraft, labels: frozenset[str]) -> str | None:
    if draft.label not in labels:
        return f"'{draft.label}' is no label of the label list."
    if not draft.quote:
        return "The quote is empty."
    if draft.occurrence < 1:
        return "The occurrence counts from 1."
    return None
