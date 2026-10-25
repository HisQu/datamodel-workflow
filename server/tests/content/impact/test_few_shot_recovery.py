"""M3-9-C6: one complete few-shot proposal survives interrupted carry-forward."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CreateItem, FewShotExampleContent, FewShotExampleVersion
from dmw.content.public.reviews import ImpactDecisionKind, ImpactDecisionRequest
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.corpus.impact import FewShotDependents
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import SegmentPath, SegmentRef
from tests.content.impact.test_impact_decisions import ACTOR, PROJECT, _merge, _proposal

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.reviews import ImpactDecision
    from tests.content.in_memory_records import InMemoryContentRecords
pytestmark = pytest.mark.asyncio


async def test_few_shots_propose_one_change_set_with_new_segment_versions(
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
            for i in range(2)
        ],
    )
    await content_module.change_sets.merge_change_set(
        initial.record.change_set_id,
        reviewed_head=initial.diff.head,
        actor=ACTOR,
        reason="Fixture.",
    )
    await _merge(content_module, view)
    original_apply = FewShotDependents.apply
    interrupted = False

    async def interrupt_after_proposal(
        owner: FewShotDependents, decisions: Sequence[ImpactDecision]
    ) -> None:
        nonlocal interrupted
        await original_apply(owner, decisions)
        if not interrupted:
            interrupted = True
            message = "Injected interruption after the complete few-shot proposal"
            raise RuntimeError(message)

    monkeypatch.setattr(FewShotDependents, "apply", interrupt_after_proposal)
    report = await content_module.impact.report(view.record.change_set_id)
    identifier = report.findings[0].dependent.identifier
    # Selecting one example still proposes all eligible examples in one change set.
    with pytest.raises(RuntimeError, match="Injected interruption"):
        await content_module.impact.decide(
            view.record.change_set_id,
            [ImpactDecisionRequest(identifier, ImpactDecisionKind.CARRY_FORWARD)],
            ACTOR,
        )
    assert all(
        f.decision is None
        for f in (await content_module.impact.report(view.record.change_set_id)).findings
    )
    with pytest.raises(DmwError) as other_curator:
        await content_module.impact.carry_forward_easy(view.record.change_set_id, UserId.generate())
    assert other_curator.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    assert "change_set_id" in other_curator.value.details
    decisions = await content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
    assert len(decisions) == 2
    collection = await content_module.project_content.project_content(PROJECT)
    proposals = await content_records.change_sets.list_for_collection(
        collection.collection_id, state=ChangeSetState.OPEN, limit=10
    )
    assert len(proposals) == 1
    proposed = await content_module.project_change_sets.change_set_view(proposals[0].change_set_id)
    assert len(proposed.diff.items) == 2
    new_document = next(d.new_reference for d in view.documents if d.key == "changes")
    assert new_document is not None
    new_source = str(SegmentRef(new_document, SegmentPath.parse("subentry.2")))
    for item in proposed.diff.items:
        assert item.new is not None
        example = await content_module.project_content.open_item(item.new)
        assert isinstance(example, FewShotExampleVersion)
        assert example.content.source == new_source
    # Main still holds the reviewed old examples until a curator merges the proposal.
    for decision in decisions:
        old = next(item.old for item in proposed.diff.items if str(item.old) == decision.identifier)
        assert old is not None
        example = await content_module.project_content.open_item(old)
        assert isinstance(example, FewShotExampleVersion)
        assert example.content.source == old_source
