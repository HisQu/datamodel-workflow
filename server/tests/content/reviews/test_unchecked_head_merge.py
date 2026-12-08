"""A head no check ran on never merges (reviews.md R-3, content.md D-13): it is checked on
request first, and then judged on what its checks find. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import ItemLocation, ProjectItemKind, ReplaceItem
from dmw.content.public.reviews import AcknowledgementRequest
from dmw.content.public.versioning import ChangeSetState
from dmw.kernel.errors import ErrorCode
from tests.content.conflicts.test_conflict_check import CORE, _core, _merged_base
from tests.content.reviews.test_reviews import MODEL_CURATOR, PROPOSER, _error_code
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule


@pytest.mark.asyncio
async def test_acknowledging_a_missing_check_run_never_merges_an_inconsistent_head(
    content_module: ContentModule,
) -> None:
    """R-3 and D-13: a head no check ran on cannot show it is consistent, so no
    acknowledgement merges it, and neither the merge nor a Thread's merge admission checks
    it. The review shows the block; once its checks are requested, the merge is judged on
    what they find. Fictional: a monk who is also a monastery, committed where the write's
    checks did not run."""
    reviews, changes = content_module.reviews, content_module.project_change_sets
    project, core = await _merged_base(content_module)
    disjoint = CORE + "ex:Monk owl:disjointWith ex:Monastery .\n"
    view = await changes.propose_change_set(
        project_id=project,
        title="Monks are no monasteries",
        edits=[ReplaceItem(item_id=core, content=_core(disjoint))],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    change_set = view.record.change_set_id
    unchecked = await changes.commit_item_edits(
        change_set,
        expected_head=view.diff.head,
        edits=[
            ReplaceItem(
                item_id=core, content=_core(disjoint + "ex:gerold a ex:Monk , ex:Monastery .\n")
            )
        ],
        actor=PROPOSER,
        run_checks=False,
        admit_pins=admit_any_pins,
    )
    assert unchecked.check_run is None
    module = ItemLocation(kind=ProjectItemKind.ONTOLOGY_MODULE, item_id=core)

    def merging(acknowledgement: AcknowledgementRequest, *, admission: bool = False) -> object:
        decide = reviews.merge_admission if admission else reviews.merge
        return decide(
            change_set,
            reviewed_head=unchecked.diff.head,
            covered_items=frozenset({module}),
            acknowledgement=acknowledgement,
            reason="Approved.",
            actor=MODEL_CURATOR,
        )

    unseen = AcknowledgementRequest(
        check_run_id=None, conflict_check_id=None, note="No checks ran; merging anyway."
    )
    refused = await _error_code(merging(unseen))
    admitted = await _error_code(merging(unseen, admission=True))
    shown = await reviews.review_view(change_set, caller_covered=frozenset({module}))

    assert refused is admitted is ErrorCode.MERGE_BLOCKED_UNCHECKED
    assert shown.change_set.check_run is None, "a refused merge checks nothing"
    assert shown.merge_blocks is not None
    assert shown.merge_blocks.unchecked
    assert shown.change_set.record.state is ChangeSetState.OPEN

    await changes.run_checks(change_set)
    checked = await reviews.review_view(change_set, caller_covered=frozenset({module}))
    assert checked.change_set.check_run is not None
    acknowledged = AcknowledgementRequest(
        check_run_id=checked.change_set.check_run.check_run_id,
        conflict_check_id=(
            checked.conflict_check.conflict_check_id if checked.conflict_check else None
        ),
        note="Merging anyway.",
    )
    blocked = await _error_code(merging(acknowledged))
    assert blocked is ErrorCode.MERGE_BLOCKED_BY_INCONSISTENCY
