"""Runs `builtin:publish_derived_records@1`: asks module B to mark the records a step made
complete for the turn's bound corpus version, and says what it found. Running it again
after a stop is harmless: B keeps the first complete set it recorded."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.corpus import DerivedRecordsValue, PublishOutcome, RecordIdentity
from dmw.content.public.process import ValueKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef
from dmw.threads.preparation.step_catalogue.derived_records_catalogue import (
    PUBLICATION_OUTPUT,
    RECORDS_INPUT,
    publication_sentence,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord


async def publish_derived_records_outputs(
    content: ContentModule, turn: TurnRecord, request: ToolTurnRequestedPayload
) -> dict[str, ToolValue]:
    corpus_version = request.versions_used.corpus_version
    if corpus_version is None:
        raise DmwError(
            ErrorCode.DEFINITION_INVALID,
            "Publishing derived records needs the Thread's bound corpus version.",
        )
    records = DerivedRecordsValue.model_validate(request.run.inputs[RECORDS_INPUT].value)
    result = await content.corpora.derived_records.publish(
        CollectionVersionRef.parse(corpus_version),
        RecordIdentity(kind=records.kind, identity=dict(records.identity)),
        ThreadEntryRef(thread_id=turn.thread_id, entry_number=turn.request_entry),
    )
    missing = 0 if result.outcome is PublishOutcome.PUBLISHED else result.missing_count
    text = publication_sentence(result.document_count, missing)
    return {
        PUBLICATION_OUTPUT: ToolValue(
            kind=ValueKind.TEXT, value=text, digest=tool_value_digest(text)
        )
    }
