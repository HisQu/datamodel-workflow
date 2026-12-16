"""Working together in review (curation-ui.md CU-9, CU-10): presence, review requests,
bulk decisions only where safe, and the inbox's sections. Fictional people and ontologies."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import CreateItem, OntologyModuleContent, ReplaceItem
from dmw.content.public.reviews import (
    PRESENCE_LIFETIME,
    BulkRefusal,
    CandidateScores,
    CandidateSource,
    CandidateSourceKind,
    CandidateState,
    ConflictFinding,
    ConflictLevel,
    FindingKind,
    MarkVerdict,
    ReviewDecisionKind,
    ReviewRequestState,
    asked_by_open_runs,
)
from dmw.content.reviews.bulk import bulk_mark_refusals
from dmw.content.reviews.presence import ReviewPresence
from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
from dmw.kernel.checks import CheckKind, CheckResult, CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, ThreadId, UserId
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins, in_a_strict_team

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ItemLocation
    from dmw.content.services.change_sets.change_set_heads import ComparedVersions

ADA: Final = UserId.generate()
"""A curator."""
BO: Final = UserId.generate()
"""A proposer."""
CY: Final = UserId.generate()
"""Another curator."""
EX: Final = FICTIONAL_NAMESPACE
CORE: Final = PREFIXES + 'ex:Monastery a owl:Class ; rdfs:label "Monastery"@en .\n'
TWO: Final = 'ex:Abbey a owl:Class ; rdfs:label "Abbey"@en .\nex:Priory a owl:Class .\n'
ABBEY: Final = f"term:{EX}Abbey"
PRIORY: Final = f"term:{EX}Priory"


def _module(turtle: str) -> OntologyModuleContent:
    return OntologyModuleContent(kind="ontology_module", name="Fictional core", turtle=turtle)


async def _proposal(content: ContentModule) -> tuple[ProjectId, ChangeSetView]:
    """Ada merges a base; Bo proposes two new classes on it."""
    project = ProjectId.generate()
    base = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Base",
        edits=[CreateItem(_module(CORE))],
        actor=ADA,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        base.record.change_set_id, reviewed_head=base.diff.head, actor=ADA, reason="Base."
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Two houses",
        edits=[ReplaceItem(item_id=base.diff.items[0].item_id, content=_module(CORE + TWO))],
        actor=BO,
        admit_pins=admit_any_pins,
    )
    return project, view


async def _curates_all(_: ProjectId, items: Sequence[ItemLocation]) -> frozenset[ItemLocation]:
    return frozenset(items)


async def _curates_nothing(_: ProjectId, __: Sequence[ItemLocation]) -> frozenset[ItemLocation]:
    return frozenset()


def test_presence_forgets_a_person_after_their_last_heartbeat() -> None:
    clock = [datetime(2026, 10, 21, 9, tzinfo=UTC)]
    presence = ReviewPresence(lambda: clock[0])
    change_set = ChangeSetId.generate()

    presence.beat(change_set, ADA, "conversation")
    clock[0] += timedelta(seconds=10)
    present = presence.beat(change_set, CY, ABBEY)
    assert [(p.user, p.unit_key) for p in present] == [(ADA, "conversation"), (CY, ABBEY)]

    clock[0] += PRESENCE_LIFETIME
    assert [p.user for p in presence.beat(change_set, CY, PRIORY)] == [CY]
    presence.leave(change_set, CY)
    assert [p.user for p in presence.beat(change_set, BO, None)] == [BO]


@pytest.mark.asyncio
async def test_a_request_is_done_once_the_asked_curator_marks_or_decides(
    content_module: ContentModule,
) -> None:
    _, view = await _proposal(content_module)
    change_set, head = view.record.change_set_id, view.diff.head
    requests = content_module.review_requests
    for_abbey = await requests.request(
        change_set, asked=CY, unit_keys=[ABBEY], note="Is Abbey a Monastery?", actor=ADA
    )
    whole = await requests.request(
        change_set, asked=CY, unit_keys=[], note="Please look at all.", actor=ADA
    )

    await content_module.review_marks.mark(
        change_set, head=head, unit_key=ABBEY, verdict=MarkVerdict.OK, note="", actor=CY
    )
    states = {r.request_id: r.state for r in await requests.list_for(change_set)}
    assert states == {
        for_abbey.request_id: ReviewRequestState.DONE,
        whole.request_id: ReviewRequestState.OPEN,
    }

    touched = frozenset(await content_module.project_change_sets.touched_items(change_set))
    await content_module.reviews.decide(
        change_set,
        kind=ReviewDecisionKind.APPROVE,
        reviewed_head=head,
        covered_items=touched,
        comment="",
        actor=CY,
        second_reviewer_required=in_a_strict_team,
    )
    assert (await requests.find(whole.request_id)).state is ReviewRequestState.DONE


@pytest.mark.asyncio
async def test_only_the_asked_person_declines_and_only_the_asker_withdraws(
    content_module: ContentModule,
) -> None:
    _, view = await _proposal(content_module)
    change_set = view.record.change_set_id
    requests = content_module.review_requests
    with pytest.raises(DmwError) as self_asked:
        await requests.request(change_set, asked=ADA, unit_keys=[], note="Me?", actor=ADA)
    assert self_asked.value.code is ErrorCode.INVALID_VALUE
    request = await requests.request(change_set, asked=CY, unit_keys=[], note="Look", actor=ADA)

    with pytest.raises(DmwError) as not_asked:
        await requests.decline(request.request_id, reason="Busy", actor=ADA)
    assert not_asked.value.code is ErrorCode.PERMISSION_DENIED
    with pytest.raises(DmwError) as not_asker:
        await requests.withdraw(request.request_id, actor=CY)
    assert not_asker.value.code is ErrorCode.PERMISSION_DENIED

    declined = await requests.decline(request.request_id, reason="Away this week", actor=CY)
    assert declined.state is ReviewRequestState.DECLINED
    assert declined.history[-1].reason == "Away this week"
    with pytest.raises(DmwError) as answered:
        await requests.withdraw(request.request_id, actor=ADA)
    assert answered.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION


@pytest.mark.asyncio
async def test_bulk_decisions_take_only_the_safe_units_and_low_scored_proposals(
    content_module: ContentModule,
) -> None:
    _, view = await _proposal(content_module)
    change_set, head = view.record.change_set_id, view.diff.head

    async def propose(term: str, total: float) -> None:
        await content_module.candidates.propose(
            change_set,
            head=head,
            term=f"{EX}{term}",
            target=f"{EX}Monastery",
            scores=CandidateScores(total=total),
            evidence=(),
            source=CandidateSource(kind=CandidateSourceKind.PERSON, person=ADA),
            actor=ADA,
        )

    # Spec: CU-6: only a proposal at or above the review threshold (0.85) needs a decision,
    # so only Abbey's holds its class back; Priory's, scored low, doesn't.
    await propose("Abbey", 0.9)
    await propose("Priory", 0.3)
    bulk = content_module.bulk_decisions
    state = await content_module.review_marks.review_state(change_set)
    with pytest.raises(DmwError) as refused:
        await bulk.mark_ok(
            change_set,
            state=state,
            head=head,
            unit_keys=[ABBEY, PRIORY, "conversation"],
            actor=ADA,
        )
    assert refused.value.details["refused"] == {
        ABBEY: BulkRefusal.OPEN_CANDIDATE.value,
        "conversation": BulkRefusal.NOT_A_CHANGE.value,
    }
    served = await content_module.review_marks.units_and_marks(change_set)
    assert not served.marks
    # Spec: SOT-02 slice 1c: the units read serves what the bulk command refuses, unit by unit.
    every = [unit.key for unit in state.units]
    with pytest.raises(DmwError) as all_refused:
        await bulk.mark_ok(change_set, state=state, head=head, unit_keys=every, actor=ADA)
    expected = {key: refusal.value for key, refusal in served.bulk_refusals.items()}
    assert all_refused.value.details["refused"] == expected
    # The two kinds the fixture has no witness for, by the same rule: a conflict about Abbey,
    # and a failing check of the module Priory is in.
    module = next(unit for unit in state.units if unit.key == PRIORY).items[0].item_id
    finding = ConflictFinding(
        ConflictLevel.CONFLICT, FindingKind.TERM_USED, None, f"{EX}Abbey", (), None, None, None
    )
    failing = CheckResult(
        f"{module}@h", CheckKind.SHAPES, CheckStatus.FAILED, "", None, (), 1, None
    )
    refusals = bulk_mark_refusals(
        state.units, findings=[finding], check_results=[failing], open_candidate_terms=set()
    )
    assert (refusals[ABBEY], refusals[PRIORY]) == (BulkRefusal.FINDING, BulkRefusal.FAILING_CHECK)

    marks = await bulk.mark_ok(change_set, state=state, head=head, unit_keys=[PRIORY], actor=ADA)
    assert [(m.unit_key, m.verdict) for m in marks] == [(PRIORY, MarkVerdict.OK)]

    # Spec: CU-9 as changed on 16 Dec: once the person confirmed what is open, a unit with an
    # open proposal is marked with the rest; what is no change, such as the overview, never is.
    with pytest.raises(DmwError) as still_refused:
        await bulk.mark_ok(
            change_set,
            state=state,
            head=head,
            unit_keys=[ABBEY, "conversation"],
            actor=ADA,
            with_findings=True,
        )
    assert still_refused.value.details["refused"] == {
        "conversation": BulkRefusal.NOT_A_CHANGE.value
    }
    confirmed = await bulk.mark_ok(
        change_set, state=state, head=head, unit_keys=[ABBEY], actor=ADA, with_findings=True
    )
    assert [(m.unit_key, m.verdict) for m in confirmed] == [(ABBEY, MarkVerdict.OK)]

    listing = await content_module.candidates.list_candidates(change_set)
    low = next(view for view in listing.candidates if view.candidate.scores.total < 0.5)
    kept = await bulk.keep_new(
        change_set,
        expected_head=head,
        candidate_ids=[low.candidate.candidate_id],
        reason="Different houses.",
        actor=ADA,
    )
    assert [c.state for c in kept] == [CandidateState.RESOLVED]


@pytest.mark.asyncio
async def test_the_units_read_belongs_to_the_head_it_names(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: SOT-02 slice 1c: a head completed between the units read's reads doesn't leak
    into the units, checks or findings it serves for the head it captured."""
    _, view = await _proposal(content_module)
    original = ProjectChangeSetService.compared_versions
    later: list[ChangeSetView] = []

    async def then_a_new_head(
        self: ProjectChangeSetService, change_set_id: ChangeSetId
    ) -> ComparedVersions:
        versions = await original(self, change_set_id)
        if not later:
            later.append(view)  # once only: the commit below reads the versions too
            grange = CreateItem(_module(PREFIXES + "ex:Grange a owl:Class .\n"))
            later[0] = await self.commit_item_edits(
                change_set_id,
                expected_head=versions.head,
                edits=[grange],
                actor=BO,
                admit_pins=admit_any_pins,
            )
        return versions

    monkeypatch.setattr(ProjectChangeSetService, "compared_versions", then_a_new_head)
    state = await content_module.review_marks.review_state(view.record.change_set_id)

    added = {item.item_id for item in later[0].diff.items} - {
        item.item_id for item in view.diff.items
    }
    assert (state.head, bool(added)) == (view.diff.head, True)
    assert not [unit.key for unit in state.units if {item.item_id for item in unit.items} & added]


@pytest.mark.asyncio
async def test_bulk_keep_refuses_a_proposal_at_the_threshold(
    content_module: ContentModule,
) -> None:
    _, view = await _proposal(content_module)
    change_set, head = view.record.change_set_id, view.diff.head
    await content_module.candidates.propose(
        change_set,
        head=head,
        term=f"{EX}Priory",
        target=f"{EX}Monastery",
        scores=CandidateScores(total=0.9),
        evidence=(),
        source=CandidateSource(kind=CandidateSourceKind.PERSON, person=ADA),
        actor=ADA,
    )
    candidate = (await content_module.candidates.list_candidates(change_set)).candidates[0]
    with pytest.raises(DmwError) as refused:
        await content_module.bulk_decisions.keep_new(
            change_set,
            expected_head=head,
            candidate_ids=[candidate.candidate.candidate_id],
            reason="Bulk",
            actor=ADA,
        )
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["refused_candidate_ids"] == [str(candidate.candidate.candidate_id)]


@pytest.mark.asyncio
async def test_the_inbox_shows_what_waits_for_the_curator_and_what_came_back_to_the_proposer(
    content_module: ContentModule,
) -> None:
    project, view = await _proposal(content_module)
    change_set, head = view.record.change_set_id, view.diff.head
    inbox = content_module.review_inbox
    await content_module.review_requests.request(
        change_set, asked=CY, unit_keys=[], note="Second opinion?", actor=ADA
    )

    ada = await inbox.inbox(
        project,
        caller=ADA,
        coverage_of=_curates_all,
        limit=20,
        second_reviewer_required=in_a_strict_team,
    )
    assert [e.review.record.change_set_id for e in ada.waiting_for_me] == [change_set]
    assert ada.waiting_for_me[0].to_approve
    assert [e.review.record.title for e in ada.recently_merged] == ["Base"]
    cy = await inbox.inbox(
        project,
        caller=CY,
        coverage_of=_curates_nothing,
        limit=20,
        second_reviewer_required=in_a_strict_team,
    )
    assert [e.requests[0].note for e in cy.waiting_for_me] == ["Second opinion?"]
    bo = await inbox.inbox(
        project,
        caller=BO,
        coverage_of=_curates_all,
        limit=20,
        second_reviewer_required=in_a_strict_team,
    )
    assert not bo.waiting_for_me, "a proposer's own change set stays in their own sections"
    assert [e.review.record.change_set_id for e in bo.my_open_proposals] == [change_set]

    touched = frozenset(await content_module.project_change_sets.touched_items(change_set))
    await content_module.reviews.decide(
        change_set,
        kind=ReviewDecisionKind.REQUEST_CHANGES,
        reviewed_head=head,
        covered_items=touched,
        comment="Abbey needs a definition.",
        actor=ADA,
        second_reviewer_required=in_a_strict_team,
    )

    bo = await inbox.inbox(
        project,
        caller=BO,
        coverage_of=_curates_all,
        limit=20,
        second_reviewer_required=in_a_strict_team,
    )
    assert not bo.my_open_proposals
    sent_back = bo.sent_back_to_me[0].sent_back
    assert sent_back is not None
    assert (sent_back.actor, sent_back.reason) == (ADA, "Abbey needs a definition.")
    ada = await inbox.inbox(
        project,
        caller=ADA,
        coverage_of=_curates_all,
        limit=20,
        second_reviewer_required=in_a_strict_team,
    )
    assert not ada.waiting_for_me


@pytest.mark.asyncio
async def test_a_request_reaches_the_inbox_beyond_the_newest_change_sets(
    content_module: ContentModule,
) -> None:
    project, view = await _proposal(content_module)
    change_set = view.record.change_set_id
    await content_module.review_requests.request(
        change_set, asked=CY, unit_keys=[], note="An older one.", actor=ADA
    )
    module = view.diff.items[0].item_id
    await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="A newer proposal",
        edits=[ReplaceItem(item_id=module, content=_module(CORE + "ex:Cell a owl:Class .\n"))],
        actor=BO,
        admit_pins=admit_any_pins,
    )

    cy = await content_module.review_inbox.inbox(
        project,
        caller=CY,
        coverage_of=_curates_nothing,
        limit=1,
        second_reviewer_required=in_a_strict_team,
    )

    assert [e.review.record.change_set_id for e in cy.waiting_for_me] == [change_set]


# Spec: the orchestrator, 15 Dec, on Johannes's 1 Dec 13:07 ("settle input threads and
# autoamtically have it just settled") and 15 Dec ("autodecline them"): a closed Run asks no one
# for anything, so a change set its review step decides leaves the curator's inbox while the
# Run is closed and comes back once it is not; the change set itself stays open and undecided.
@pytest.mark.asyncio
async def test_a_closed_runs_review_leaves_the_inbox_until_the_run_is_reopened(
    content_module: ContentModule,
) -> None:
    project, view = await _proposal(content_module)
    change_set = view.record.change_set_id
    run = ThreadId.generate()
    await content_module.review_subjects.claim(change_set, thread_id=run, step_key="review")
    ada = await content_module.review_inbox.inbox(
        project,
        caller=ADA,
        coverage_of=_curates_all,
        limit=20,
        second_reviewer_required=in_a_strict_team,
    )
    assert [e.review.record.change_set_id for e in ada.waiting_for_me] == [change_set]

    assert asked_by_open_runs(ada, frozenset({run})).waiting_for_me == ()
    assert asked_by_open_runs(ada, frozenset({ThreadId.generate()})) == ada
