"""Spec: threads.md, As built: fork continuation and reruns, notes on kept steps (Johannes,
26 Oct evening: "Yes show a small note!"). A kept step gets a note for each item it read
that has another version at the fork's content version, and none for a newer content
version alone, for a read that cannot be compared, or when its reads are not recorded;
human steps read nothing. Pure; fictional IDs."""

from __future__ import annotations

from typing import Final

from dmw.kernel.ids import CollectionId, ItemId, ThreadId, TurnId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.domain.entries import KeptInputChange
from dmw.threads.domain.fork_notes import RecordedReads, kept_input_changes, recorded_reads
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.turn_entries import PlaceholderUse, TurnRequestedPayload
from tests.threads.log_builder import OUTLINE, LogBuilder

LABELS_V1: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("1" * 40))
LABELS_V2: Final = VersionRef(item_id=LABELS_V1.item_id, version=GitObjectId("2" * 40))
DOCUMENT: Final = f"{VersionRef(item_id=ItemId.generate(), version=GitObjectId('4' * 40))}#head"
OTHER: Final = str(
    CollectionVersionRef(collection_id=CollectionId.generate(), commit=GitObjectId("5" * 40))
)


def _annotated(log: LogBuilder, reads: tuple[str, ...], *, finish: bool = True) -> None:
    """An `annotate` turn whose `labels` placeholder read `reads`."""
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    payload = log.entries[-1].payload
    assert isinstance(payload, TurnRequestedPayload)
    use = PlaceholderUse(
        placeholder="labels",
        source="selector",
        selector_kind="label_list",
        selector_version=1,
        references_read=reads,
        input_entry=None,
        reduction_level=0,
    )
    used = payload.versions_used.model_copy(update={"placeholders": (use,)})
    log.entries[-1] = log.entries[-1].model_copy(
        update={"payload": payload.model_copy(update={"versions_used": used})}
    )
    if finish:
        log.finished(turn, request)


def test_the_latest_completed_run_is_what_the_step_read() -> None:
    log = LogBuilder().started(workflow=True)
    _annotated(log, (str(LABELS_V1),))
    _annotated(log, (str(LABELS_V2),), finish=False)  # still running: not what was kept

    reads = recorded_reads(log.entries, "annotate")

    assert reads == RecordedReads(step_key="annotate", reads=(("labels", str(LABELS_V1)),))
    assert recorded_reads(log.entries, "review") is None, "a human step reads nothing"


def test_a_note_for_each_changed_item_read() -> None:
    reads = RecordedReads(
        step_key="annotate",
        reads=(("labels", str(LABELS_V1)), ("document", DOCUMENT), ("labels", OTHER)),
    )
    current: dict[str, str | None] = {str(LABELS_V1): str(LABELS_V2), DOCUMENT: None, OTHER: None}

    notes = kept_input_changes(reads, current)

    assert notes == (
        KeptInputChange(
            step_key="annotate", input="labels", read=str(LABELS_V1), now=str(LABELS_V2)
        ),
    ), "reads that cannot be compared get no note"


def test_no_note_when_the_model_moved_but_what_the_step_read_did_not() -> None:
    """A newer content version alone is no note: only the items the step read count."""
    reads = RecordedReads(step_key="annotate", reads=(("labels", str(LABELS_V1)),))

    assert kept_input_changes(reads, {str(LABELS_V1): str(LABELS_V1)}) == ()


def test_no_note_when_the_step_recorded_no_reads() -> None:
    """A turn that recorded no selector reads: say nothing rather than guess."""
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))

    reads = recorded_reads(log.entries, "annotate")

    assert reads == RecordedReads(step_key="annotate", reads=())
    assert kept_input_changes(reads, {}) == ()


def test_a_threads_kept_step_shows_its_note_until_it_runs_again() -> None:
    """R3-03: the Thread shows the notes its fork recorded on the kept steps, from the
    fork's entry, not resolved again; a step that runs again loses its note."""
    parent = LogBuilder().started(workflow=True)
    _annotated(parent, (str(LABELS_V1),))
    note = KeptInputChange(
        step_key="annotate", input="labels", read=str(LABELS_V1), now=str(LABELS_V2)
    )
    fork = LogBuilder(thread_id=ThreadId.generate(), first=parent.first + len(parent.entries))
    fork.forked(f"{parent.thread_id}#{fork.first - 1}", kept_input_changes=(note,))

    view = fold_path([*parent.entries, *fork.entries], OUTLINE, first_own_number=fork.first)
    assert view.kept_input_changes == (note,)

    turn = TurnId.generate()
    fork.requested(turn, step_key="annotate")
    rerun = fold_path([*parent.entries, *fork.entries], OUTLINE, first_own_number=fork.first)
    assert rerun.kept_input_changes == (), "its kept result is being replaced"
