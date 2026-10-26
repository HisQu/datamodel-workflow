"""Spec: threads.md, As built: fork continuation and reruns, notes on kept steps (Johannes,
26 Oct evening: "Yes show a small note!"). A kept step that read data at another version
than the fork binds gets a note for each such read and for the content version; a read
that cannot be compared gets none; human steps read nothing. Pure; fictional IDs."""

from __future__ import annotations

from typing import Final

from dmw.kernel.ids import CollectionId, ItemId, TurnId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.domain.entries import KeptInputChange
from dmw.threads.domain.fork_notes import RecordedReads, kept_input_changes, recorded_reads
from dmw.threads.domain.turn_entries import PlaceholderUse, TurnRequestedPayload
from tests.threads.log_builder import CONTENT_VERSION, LogBuilder

LABELS_V1: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("1" * 40))
LABELS_V2: Final = VersionRef(item_id=LABELS_V1.item_id, version=GitObjectId("2" * 40))
NEWER: Final = CollectionVersionRef(
    collection_id=CONTENT_VERSION.collection_id, commit=GitObjectId("3" * 40)
)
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

    assert reads == RecordedReads(
        step_key="annotate",
        content_version=str(CONTENT_VERSION),
        reads=(("labels", str(LABELS_V1)),),
    )
    assert recorded_reads(log.entries, "review") is None, "a human step reads nothing"


def test_a_note_for_each_changed_read_and_the_content_version() -> None:
    reads = RecordedReads(
        step_key="annotate",
        content_version=str(CONTENT_VERSION),
        reads=(("labels", str(LABELS_V1)), ("document", DOCUMENT), ("labels", OTHER)),
    )
    current: dict[str, str | None] = {str(LABELS_V1): str(LABELS_V2), DOCUMENT: None, OTHER: None}

    notes = kept_input_changes(reads, str(NEWER), current)

    assert notes == (
        KeptInputChange(step_key="annotate", input=None, read=str(CONTENT_VERSION), now=str(NEWER)),
        KeptInputChange(
            step_key="annotate", input="labels", read=str(LABELS_V1), now=str(LABELS_V2)
        ),
    ), "reads that cannot be compared get no note"


def test_no_note_when_the_step_read_what_the_fork_binds() -> None:
    reads = RecordedReads(
        step_key="annotate",
        content_version=str(CONTENT_VERSION),
        reads=(("labels", str(LABELS_V1)),),
    )

    assert kept_input_changes(reads, str(CONTENT_VERSION), {str(LABELS_V1): str(LABELS_V1)}) == ()
