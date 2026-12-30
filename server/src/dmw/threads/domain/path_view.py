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

from dmw.threads.domain.entries import ThreadStartedPayload
from dmw.threads.domain.path_corrections import PathCorrections
from dmw.threads.domain.path_fold import _Fold
from dmw.threads.domain.turn_entries import OutputKind, TurnRequestedPayload

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView, WorkflowOutline


def with_one_start(path: Iterable[ThreadEntry]) -> Iterator[ThreadEntry]:
    """The path as its readers take it. A Run has one start, its path's first entry: whose Run
    it is, its host, title, settings and data are that start's. A start entry after it only
    begins again, on the Workflow and content version it names, which are asked of the Run's
    project where they are opened."""
    first: object = None
    for entry in path:
        later = entry.payload
        if isinstance(first, ThreadStartedPayload) and isinstance(later, ThreadStartedPayload):
            at = {"content_version": later.bindings.content_version}
            begun = {
                "workflow": later.workflow,
                "bindings": first.bindings.model_copy(update=at),
                "input_values": first.input_values if later.workflow == first.workflow else {},
            }
            yield entry.model_copy(update={"payload": first.model_copy(update=begun)})
        else:
            yield entry
        first = first or later


def fold_path(
    entries: Iterable[ThreadEntry], outline: WorkflowOutline | None, *, first_own_number: int
) -> PathView:
    """The view of a path whose own entries start at `first_own_number`. `outline` is the
    path's current Workflow, or `None` for a free Thread."""
    fold = _Fold(outline=outline, first_own_number=first_own_number)
    corrections = PathCorrections()
    for entry in with_one_start(entries):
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
