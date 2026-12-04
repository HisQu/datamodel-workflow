"""Re-anchor a result in canonical span order without changing its individuals."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.knowledge.domain.facts import (
    CarriedForwardGeneration,
    ExtractionFacts,
    RecordedAnnotation,
    RecordedEvidence,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentRef

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class CarriedAnchor:
    segment: SegmentRef
    start: int
    end: int


def evidence_spans(facts: ExtractionFacts) -> tuple[RecordedAnnotation | RecordedEvidence, ...]:
    if facts.instance_data is None:
        return facts.annotations
    return tuple(
        span for statement in facts.instance_data.statements for span in statement.evidence
    )


def carried_facts(
    facts: ExtractionFacts,
    anchors: Mapping[int, CarriedAnchor],
    meta: CarriedForwardGeneration,
    revision: int,
) -> ExtractionFacts:
    spans = evidence_spans(facts)
    if not anchors or any(index < 0 or index >= len(spans) for index in anchors):
        raise DmwError(
            ErrorCode.INVALID_VALUE, "Carried anchors must name existing evidence spans."
        )
    replacements: list[RecordedAnnotation | RecordedEvidence] = []
    for index, span in enumerate(spans):
        anchor = anchors.get(index)
        if anchor is None:
            replacements.append(span)
            continue
        if (
            anchor.start < 0
            or anchor.end <= anchor.start
            or anchor.end - anchor.start != len(span.quote)
        ):
            raise DmwError(
                ErrorCode.INVALID_VALUE, "A carried span needs the exact quote's offsets."
            )
        replacements.append(
            span.model_copy(
                update={
                    "segment": str(anchor.segment),
                    "start": anchor.start,
                    "end": anchor.end,
                }
            )
        )
    documents = tuple(
        sorted({str(SegmentRef.parse(span.segment).document) for span in replacements})
    )
    primary = str(anchors[min(anchors)].segment.document)
    for index, anchor in anchors.items():
        if str(SegmentRef.parse(spans[index].segment).document) == facts.document:
            primary = str(anchor.segment.document)
            break
    data = facts.model_dump(mode="json")
    data.update(
        revision=revision,
        generation=meta.model_dump(mode="json"),
        recorded_at=meta.at,
        document=primary,
        documents=documents if len(documents) > 1 else (),
    )
    if facts.instance_data is None:
        data["annotations"] = [span.model_dump(mode="json") for span in replacements]
    else:
        instance = facts.instance_data.model_dump(mode="json")
        instance["entity_root"] = facts.instance_data.entity_root or str(facts.source)
        statements = []
        offset = 0
        for statement in facts.instance_data.statements:
            updated = statement.model_dump(mode="json")
            count = len(statement.evidence)
            updated["evidence"] = [
                span.model_dump(mode="json") for span in replacements[offset : offset + count]
            ]
            statements.append(updated)
            offset += count
        instance["statements"] = statements
        data["instance_data"] = instance
    return ExtractionFacts.model_validate(data)
