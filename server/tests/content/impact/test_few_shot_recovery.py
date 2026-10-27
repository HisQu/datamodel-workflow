"""M3-9-C6: carried few-shot examples join one open proposal and survive interruption."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CreateItem, FewShotExampleContent, FewShotExampleVersion
from dmw.content.public.reviews import ImpactDecisionKind, ImpactDecisionRequest
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.corpus.impact import FewShotDependents
from dmw.kernel.ids import UserId
from dmw.kernel.refs import SegmentPath, SegmentRef
from tests.content.impact.test_impact_decisions import ACTOR, PROJECT, _merge, _proposal
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from dmw.content.public.reviews import ImpactDecision
    from dmw.content.public.services import ImpactReport
    from tests.content.in_memory_records import InMemoryContentRecords
pytestmark = pytest.mark.asyncio


async def test_carried_examples_join_the_open_proposal_and_a_closed_one_is_followed(
    content_module: ContentModule,
    content_records: InMemoryContentRecords,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view, source = await _proposal(content_module)
    source.dependents = []
    anchor = next(d.old_reference for d in view.documents if d.key == "changes")
    assert anchor is not None
    old_source = str(SegmentRef(anchor, SegmentPath.parse("subentry.2")))
    initial = await content_module.project_change_sets.propose_change_set(
        project_id=PROJECT,
        title="Fictional examples",
        actor=ACTOR,
        edits=[
            CreateItem(
                FewShotExampleContent(
                    kind="few_shot_example",
                    name=f"Fictional example {i}",
                    input_text="Unchanged.",
                    source=old_source,
                    output_turtle="",
                    notes="",
                    tags=(),
                )
            )
            for i in range(3)
        ],
        admit_pins=admit_any_pins,
    )
    await content_module.change_sets.merge_change_set(
        initial.record.change_set_id,
        reviewed_head=initial.diff.head,
        actor=ACTOR,
        reason="Fixture.",
    )
    await _merge(content_module, view)
    change_set = view.record.change_set_id
    original_apply = FewShotDependents.apply
    interrupted = False

    async def interrupt_after_proposal(
        owner: FewShotDependents, decisions: Sequence[ImpactDecision], report: ImpactReport
    ) -> None:
        nonlocal interrupted
        await original_apply(owner, decisions, report)
        if not interrupted:
            interrupted = True
            message = "Injected interruption after the few-shot proposal"
            raise RuntimeError(message)

    monkeypatch.setattr(FewShotDependents, "apply", interrupt_after_proposal)
    first, second, third = (
        f.dependent.identifier for f in (await content_module.impact.report(change_set)).findings
    )
    with pytest.raises(RuntimeError, match="Injected interruption"):
        await content_module.impact.decide(
            change_set, [ImpactDecisionRequest(first, ImpactDecisionKind.CARRY_FORWARD)], ACTOR
        )
    assert all(
        f.decision is None for f in (await content_module.impact.report(change_set)).findings
    )
    # A manual decision on one example records that example only; the retry resumes.
    (decision,) = await content_module.impact.decide(
        change_set, [ImpactDecisionRequest(first, ImpactDecisionKind.CARRY_FORWARD)], ACTOR
    )
    assert decision.identifier == first
    (proposal,) = await _open_proposals(content_module, content_records)
    assert await _carried(content_module, proposal) == {first: decision.new_anchor}
    # Another curator's later carry joins the same open proposal.
    other = UserId.generate()
    (joined,) = await content_module.impact.decide(
        change_set, [ImpactDecisionRequest(second, ImpactDecisionKind.CARRY_FORWARD)], other
    )
    (same,) = await _open_proposals(content_module, content_records)
    assert same.record.change_set_id == proposal.record.change_set_id
    assert await _carried(content_module, same) == {
        first: decision.new_anchor,
        second: joined.new_anchor,
    }
    # Once that proposal is closed, the next carry opens its own.
    await content_module.change_sets.scrap_change_set(
        proposal.record.change_set_id, actor=ACTOR, reason="Fictional curator closed it."
    )
    (last,) = await content_module.impact.carry_forward_easy(change_set, ACTOR)
    assert last.identifier == third
    (follower,) = await _open_proposals(content_module, content_records)
    assert follower.record.change_set_id != proposal.record.change_set_id
    assert await _carried(content_module, follower) == {third: last.new_anchor}


async def _open_proposals(
    content: ContentModule, records: InMemoryContentRecords
) -> list[ChangeSetView]:
    collection = await content.project_content.project_content(PROJECT)
    return [
        await content.project_change_sets.change_set_view(record.change_set_id)
        for record in await records.change_sets.list_for_collection(
            collection.collection_id, state=ChangeSetState.OPEN, limit=10
        )
    ]


async def _carried(content: ContentModule, proposal: ChangeSetView) -> dict[str, str | None]:
    """Each proposed example's old version and its new source."""
    carried: dict[str, str | None] = {}
    for item in proposal.diff.items:
        assert item.new is not None
        example = await content.project_content.open_item(item.new)
        assert isinstance(example, FewShotExampleVersion)
        carried[str(item.old)] = example.content.source
    return carried
