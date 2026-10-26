"""Quiet notes on kept steps whose data has changed since they ran (threads.md, As built:
fork continuation and reruns; Johannes, 26 Oct evening: "Yes show a small note!").

A fork keeps what the person keeps, with the versions it was made with; DMW never makes
a kept step run again. When a kept step read data whose version differs from what the
fork now binds, the fork records a note, such as "made with label list v1; v2 exists".
Data here is what the step's selectors read (a project artifact, a label list, ontology
terms) and the content version. The fork service resolves each read item at the fork's
content version through module B and records the result once, with the fork decision. A
version that cannot be compared is left out: the note never guesses.

Pure: what a step's last completed run read, and which of those reads differ.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.domain.entries import KeptInputChange
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import TurnFinishedPayload, TurnRequestedPayload
from dmw.threads.protocol.turns import TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.threads.domain.entries import ThreadEntry


@dataclass(frozen=True, slots=True)
class RecordedReads:
    """What one run of a step read, as its request entry recorded it."""

    step_key: str
    content_version: str
    reads: tuple[tuple[str, str], ...]
    """(placeholder or tool input, a reference its selector read), in recorded order."""


def recorded_reads(path: Sequence[ThreadEntry], step_key: str) -> RecordedReads | None:
    """The reads of the step's latest completed agent or tool turn on `path`; `None` for
    a step with none, such as a human step or a skipped one."""
    completed = {
        entry.payload.turn_id
        for entry in path
        if isinstance(entry.payload, TurnFinishedPayload | ToolTurnFinishedPayload)
        and entry.payload.outcome is TurnOutcome.COMPLETED
    }
    for entry in reversed(path):
        payload = entry.payload
        if (
            not isinstance(payload, TurnRequestedPayload | ToolTurnRequestedPayload)
            or payload.step_key != step_key
            or payload.turn_id not in completed
        ):
            continue
        if isinstance(payload, TurnRequestedPayload):
            used = payload.versions_used
            reads = tuple(
                (use.placeholder, reference)
                for use in used.placeholders
                if use.source == "selector"
                for reference in use.references_read
            )
            return RecordedReads(step_key, used.content_version, reads)
        tool_used = payload.versions_used
        tool_reads = tuple(
            (use.input, reference)
            for use in tool_used.inputs
            if use.source == "selector"
            for reference in use.references_read
        )
        return RecordedReads(step_key, tool_used.content_version, tool_reads)
    return None


def kept_input_changes(
    recorded: RecordedReads, content_version: str, current: Mapping[str, str | None]
) -> tuple[KeptInputChange, ...]:
    """The notes for one kept step: the content version if the fork binds another one, and
    each read whose item has another version at the fork's content version. `current` maps
    a reference read to that item's version there, or to `None` where it cannot be
    compared (not an item of the model, or not found): such reads get no note."""
    changes: list[KeptInputChange] = []
    if recorded.content_version != content_version:
        changes.append(
            KeptInputChange(
                step_key=recorded.step_key,
                input=None,
                read=recorded.content_version,
                now=content_version,
            )
        )
    seen: set[str] = set()
    for name, reference in recorded.reads:
        now = current.get(reference)
        if now is None or now == reference or reference in seen:
            continue
        seen.add(reference)
        changes.append(
            KeptInputChange(step_key=recorded.step_key, input=name, read=reference, now=now)
        )
    return tuple(changes)
