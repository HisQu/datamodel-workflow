"""An example's last change, for the cut-off (vector-search.md V-7, Q-OS-5): an example changed
and changed back was last changed when it was changed back, not when its blob first appeared
(Sol round 1 of the library batch, S1)."""

from __future__ import annotations

from datetime import UTC, datetime

from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.project.example_eligibility import last_change
from dmw.content.versions.item_changes import proposal_of
from dmw.content.versions.label_history import HistoryStep, ItemStep, LabelIndex
from dmw.content.versions.reasons import ChangeReason
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId

EXAMPLE = ItemId.generate()
A, B = GitObjectId("a" * 40), GitObjectId("b" * 40)
FIRST, SECOND, THIRD, FOURTH = (GitObjectId(c * 40) for c in "1234")


def _step(commit: GitObjectId, blob: GitObjectId | None) -> HistoryStep:
    changed = proposal_of(frozenset({ChangeReason.CONTENT_CHANGED}))
    items = (
        ()
        if blob is None
        else (ItemStep(ProjectItemKind.FEW_SHOT_EXAMPLE, EXAMPLE, blob, changed),)
    )
    return HistoryStep(
        commit=commit,
        committed_at=datetime(2026, 10, 27, tzinfo=UTC),
        change_line="A fictional change",
        items=items,
        whole=changed,
        confirmation=None,
    )


def test_the_last_change_is_the_latest_label_at_or_before_the_version() -> None:
    index = LabelIndex()
    for commit, blob in ((FIRST, A), (SECOND, B), (THIRD, A), (FOURTH, None)):
        index.apply(_step(commit, blob))
    assert index.by_blob[EXAMPLE, A].commit == FIRST  # the blob's first label, kept on purpose
    assert last_change(index, EXAMPLE, FOURTH) == THIRD
    assert last_change(index, EXAMPLE, SECOND) == SECOND
    assert last_change(index, ItemId.generate(), FOURTH) is None
