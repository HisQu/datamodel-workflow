"""The fold of a Thread's path into what the runner decides on (threads.md T-7).

`fold_path(entries, outline)` reads the path's entries in order, ancestors' first, and
returns a `PathView`: state and host, settings and bindings, the open turn, uncovered
messages, Workflow progress per step key and the latest output of every step part.
Workflow progress uses the step progress state machine; a log whose entries do not fit
it is a defect (`thread_log_invalid`), never ignored.

Only the Thread's own entries make a message pending or a step eligible to start by
itself: nothing runs at a fork (T-10), and `automatic` fires only on progress in this
Thread (FR-THREAD-2).
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.threads.domain.path_corrections import PathCorrections
from dmw.threads.domain.path_fold import _Fold
from dmw.threads.domain.turn_entries import OutputKind, TurnRequestedPayload

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView, WorkflowOutline


def fold_path(
    entries: Iterable[ThreadEntry], outline: WorkflowOutline | None, *, first_own_number: int
) -> PathView:
    """The view of a path whose own entries start at `first_own_number`. `outline` is the
    path's current Workflow, or `None` for a free Thread."""
    fold = _Fold(outline=outline, first_own_number=first_own_number)
    corrections = PathCorrections()
    for entry in entries:
        if isinstance(entry.payload, TurnRequestedPayload):
            # A talk never owes an output (M8 F1): one that ends with an answer only leaves
            # its step done with the result it had, and the review asks again.
            fold.required_outputs[entry.number] = (
                entry.payload.expected_output.required
                and entry.payload.expected_output.kind is not OutputKind.TEXT
                and entry.payload.talk is None
            )
            if entry.payload.talk is not None:
                fold.talks.add(entry.number)
        if entry.number >= first_own_number:
            open_turn = fold.header_or_none.open_turn if fold.header_or_none else None
            corrections.before(entry, open_turn, fold.messages.covered_by_open_turn)
        fold.apply(entry)
    return replace(fold.result(), asked_correction=corrections.asked)
