"""The lines of an agent step's instance-data draft file (threads.md T-3b): one JSON object
per line, a statement or the one prefixes line, each ended by a line feed alone (a JSON
string may hold other line breaks, such as U+2028). The check reads them
(`output_checks.instance_data_drafts`); a talk writes a recorded result back into them, so its
agent corrects that result in its draft (F105)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.checks import ClaimKind
from dmw.kernel.refs import SegmentRef
from dmw.threads.domain.turn_entries import MAXIMUM_ANNOTATION_NOTE, MAXIMUM_QUOTE

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.threads.domain.turn_entries import InstanceDataSet


class _Line(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class DraftEvidenceLine(_Line):
    document: str | None = None
    """The document version, where it is not the navigation document (W-15)."""
    segment_path: Annotated[str, Field(min_length=1, max_length=500)]
    quote: Annotated[str, Field(min_length=1, max_length=MAXIMUM_QUOTE)]
    occurrence: Annotated[int, Field(ge=1)] = 1


class DraftStatementLine(_Line):
    """A statement holds what a recorded one may hold: no line caps its Turtle or its spans,
    since a talk writes recorded statements back as lines (#272); the draft file's own size
    limit bounds them (`draft_read_limit`)."""

    turtle: Annotated[str, Field(min_length=1)]
    evidence: Annotated[list[DraftEvidenceLine], Field(min_length=1)]
    note: Annotated[str, Field(max_length=MAXIMUM_ANNOTATION_NOTE)] = ""
    claim: ClaimKind = ClaimKind.EXPLICIT


class DraftPrefixesLine(_Line):
    prefixes: Annotated[str, Field(max_length=5000)]


type EvidenceSpan = tuple[str, int, int]
"""(segment reference, start, end) of a recorded span."""


def instance_data_draft_text(
    recorded: InstanceDataSet, occurrences: Mapping[EvidenceSpan, int]
) -> str:
    """`recorded` as draft lines, one statement each: its triples as Turtle, each span as the
    agent names it (segment path, quote and the quote's occurrence in the segment, from
    `occurrences`), and the document only where it is not the set's own."""
    lines: list[str] = []
    for statement in recorded.statements:
        evidence: list[DraftEvidenceLine] = []
        for span in statement.evidence:
            segment = SegmentRef.parse(span.segment)
            document = str(segment.document)
            evidence.append(
                DraftEvidenceLine(
                    document=None if document == recorded.document else document,
                    segment_path=str(segment.segment_path),
                    quote=span.quote,
                    occurrence=occurrences.get((span.segment, span.start, span.end), 1),
                )
            )
        line = DraftStatementLine(
            turtle="\n".join(statement.triples),
            evidence=evidence,
            note=statement.note,
            claim=statement.claim,
        )
        lines.append(line.model_dump_json(exclude_defaults=True))
    return "".join(f"{line}\n" for line in lines)
