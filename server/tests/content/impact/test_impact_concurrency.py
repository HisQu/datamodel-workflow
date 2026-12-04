"""C6: manual and bulk span decisions cannot interleave selection, apply and recording."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.api.knowledge_impact import KnowledgeImpact
from dmw.content.public.reviews import ImpactDecisionKind, ImpactDecisionRequest
from dmw.data import CurationState
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.content.impact.test_knowledge_impact import ACTOR, PROJECT, _accept, _facts, _sources

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.reviews import ImpactDecision
    from dmw.content.public.services import ImpactReport
    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.mark.parametrize("bulk", [False, True])
async def test_manual_decisions_conflict_with_in_flight_apply_then_can_finish(
    content_module: ContentModule,
    knowledge: KnowledgeData,
    monkeypatch: pytest.MonkeyPatch,
    *,
    bulk: bool,
) -> None:
    """Spec: C6 bulk revisions complete; K-11 manual staging cannot lose concurrent siblings."""
    view, old, _ = await _sources(content_module)
    initial = await _facts(content_module, old, "subentry.2", "Unchanged.", 17)
    facts = initial.model_copy(
        update={"annotations": (initial.annotations[0], initial.annotations[0])}
    )
    await _accept(knowledge, facts)
    content_module.impact.add_source(KnowledgeImpact(knowledge, content_module))
    await content_module.corpus_change_sets.merge(
        view.record.change_set_id, reviewed_head=view.head, actor=ACTOR, reason="Inspected."
    )
    entered, release = asyncio.Event(), asyncio.Event()
    original = KnowledgeImpact.apply
    paused = False

    async def pause_after_apply(
        owner: KnowledgeImpact, decisions: Sequence[ImpactDecision], report: ImpactReport
    ) -> None:
        nonlocal paused
        await original(owner, decisions, report)
        if not paused:
            paused = True
            entered.set()
            await asyncio.wait_for(release.wait(), timeout=5)

    monkeypatch.setattr(KnowledgeImpact, "apply", pause_after_apply)
    request = ImpactDecisionRequest(f"{facts.key}~0", ImpactDecisionKind.CARRY_FORWARD)
    first = asyncio.create_task(
        content_module.impact.carry_forward_easy(view.record.change_set_id, ACTOR)
        if bulk
        else content_module.impact.decide(view.record.change_set_id, [request], ACTOR)
    )
    await asyncio.wait_for(entered.wait(), timeout=5)
    second = ImpactDecisionRequest(
        f"{facts.key}~1",
        ImpactDecisionKind.KEEP_HISTORICAL if bulk else ImpactDecisionKind.CARRY_FORWARD,
    )
    try:
        with pytest.raises(DmwError) as conflict:
            await content_module.impact.decide(view.record.change_set_id, [second], ACTOR)
        assert conflict.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    finally:
        release.set()
        await first
    if not bulk:
        await content_module.impact.decide(view.record.change_set_id, [second], ACTOR)
    revisions = await knowledge.extractions.list_of_project(PROJECT, state=CurationState.PROPOSED)
    assert len(revisions) == 1
    report = await content_module.impact.report(view.record.change_set_id)
    assert len(report.findings) == 2
    assert all(
        f.decision is not None and f.decision.decision is ImpactDecisionKind.CARRY_FORWARD
        for f in report.findings
    )
