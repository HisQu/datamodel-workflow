"""Review decisions and the merge rule (reviews.md R-1 to R-3): a merge needs every touched
item's curator on the reviewed head, stale decisions are refused, and open conflicts need
an acknowledgement that is recorded with the merge. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import (
    CompetencyQuestionContent,
    ItemLocation,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.public.reviews import AcknowledgementRequest, ConflictLevel, ReviewDecisionKind
from dmw.content.public.versioning import ChangeSetState
from dmw.content.services.change_sets.change_sets import ChangeSetService
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import ChangeSetOutcomeRecorded
from dmw.kernel.ids import ThreadId, UserId
from tests.content.conflicts.test_conflict_check import CORE, MONK_QUERY, _core, _merged_base
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.events import EventBus

PROPOSER: Final = UserId.generate()
MODEL_CURATOR: Final = UserId.generate()
QUESTION_CURATOR: Final = UserId.generate()


async def _renaming_change_set(
    content: ContentModule,
) -> tuple[ChangeSetView, ItemLocation, ItemLocation]:
    """Renames ex:Monk, which an example and a question use, and rewrites the question:
    one change set touching an ontology module and a competency question."""
    project, core = await _merged_base(content)
    listing = await content.project_content.list_items(
        await content.project_content.latest_version(project), offset=0, limit=50
    )
    question = next(i for i in listing.items if i.kind is ProjectItemKind.COMPETENCY_QUESTION)
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Rename monks",
        edits=[
            ReplaceItem(item_id=core, content=_core(CORE.replace("ex:Monk", "ex:Monastic"))),
            ReplaceItem(
                item_id=question.item_id,
                content=CompetencyQuestionContent(
                    kind="competency_question",
                    question="Which monks lived where?",
                    sparql=MONK_QUERY.replace("ex:Monk", "ex:Monastic"),
                    example_answer=None,
                    expected_result=None,
                    tags=(),
                ),
            ),
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    return (
        view,
        ItemLocation(kind=ProjectItemKind.ONTOLOGY_MODULE, item_id=core),
        ItemLocation(kind=ProjectItemKind.COMPETENCY_QUESTION, item_id=question.item_id),
    )


async def _error_code(work: object) -> ErrorCode:
    with pytest.raises(DmwError) as raised:
        await work  # type: ignore[misc]
    return raised.value.code


@pytest.mark.asyncio
async def test_merge_needs_every_touched_items_curator_on_the_reviewed_head(
    content_module: ContentModule,
) -> None:
    reviews = content_module.reviews
    view, module, question = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id
    head = view.diff.head

    assert (
        await _error_code(
            reviews.merge(
                change_set,
                reviewed_head=head,
                covered_items=frozenset({module}),
                acknowledgement=None,
                reason="Only the model curator.",
                actor=MODEL_CURATOR,
            )
        )
        is ErrorCode.REVIEW_APPROVALS_MISSING
    )
    assert (
        await _error_code(
            reviews.decide(
                change_set,
                kind=ReviewDecisionKind.APPROVE,
                reviewed_head=view.diff.base,
                covered_items=frozenset({question}),
                comment="",
                actor=QUESTION_CURATOR,
            )
        )
        is ErrorCode.REVIEW_DECISION_STALE
    )

    approved = await reviews.decide(
        change_set,
        kind=ReviewDecisionKind.APPROVE,
        reviewed_head=head,
        covered_items=frozenset({question}),
        comment="The question follows the rename.",
        actor=QUESTION_CURATOR,
    )
    assert approved.summary.uncovered == (module,)
    assert approved.open_findings.conflict_finding_count > 0
    assert (
        await _error_code(
            reviews.merge(
                change_set,
                reviewed_head=head,
                covered_items=frozenset({module}),
                acknowledgement=None,
                reason="Approved by both.",
                actor=MODEL_CURATOR,
            )
        )
        is ErrorCode.REVIEW_ACKNOWLEDGEMENT_REQUIRED
    )

    conflict_check = approved.conflict_check
    check_run = approved.change_set.check_run
    assert conflict_check is not None
    assert check_run is not None
    merged = await reviews.merge(
        change_set,
        reviewed_head=head,
        covered_items=frozenset({module}),
        acknowledgement=AcknowledgementRequest(
            check_run_id=check_run.check_run_id,
            conflict_check_id=conflict_check.conflict_check_id,
            note="The example is updated in a follow-up change set.",
        ),
        reason="Approved by both.",
        actor=MODEL_CURATOR,
    )

    assert merged.change_set.record.state is ChangeSetState.MERGED
    merge = merged.decisions[0]
    assert merge.kind is ReviewDecisionKind.MERGE
    assert merge.acknowledgement is not None
    assert merge.acknowledgement.conflict_check_id == conflict_check.conflict_check_id
    assert (
        merge.acknowledgement.open_findings.conflict_finding_count
        == (conflict_check.outcome.counts[ConflictLevel.CONFLICT])
    )


@pytest.mark.asyncio
async def test_merge_admission_refuses_what_merge_refuses_and_writes_nothing(
    content_module: ContentModule,
) -> None:
    """A Thread's merge answer is admitted with B's merge rules (ADR-0026-D2); the merge
    itself runs later, in the merge step."""
    reviews = content_module.reviews
    view, module, question = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id
    head = view.diff.head

    def admission(acknowledgement: AcknowledgementRequest | None) -> object:
        return reviews.merge_admission(
            change_set,
            reviewed_head=head,
            covered_items=frozenset({module}),
            acknowledgement=acknowledgement,
            reason="Approved by both.",
            actor=MODEL_CURATOR,
        )

    assert await _error_code(admission(None)) is ErrorCode.REVIEW_APPROVALS_MISSING
    approved = await reviews.decide(
        change_set,
        kind=ReviewDecisionKind.APPROVE,
        reviewed_head=head,
        covered_items=frozenset({question}),
        comment="",
        actor=QUESTION_CURATOR,
    )
    assert await _error_code(admission(None)) is ErrorCode.REVIEW_ACKNOWLEDGEMENT_REQUIRED
    conflict_check = approved.conflict_check
    check_run = approved.change_set.check_run
    assert conflict_check is not None
    assert check_run is not None
    await admission(
        AcknowledgementRequest(
            check_run_id=check_run.check_run_id,
            conflict_check_id=conflict_check.conflict_check_id,
            note="The example is updated in a follow-up change set.",
        )
    )  # type: ignore[misc]

    after = await reviews.review_view(change_set, caller_covered=frozenset())
    assert after.change_set.record.state is ChangeSetState.OPEN
    assert [decision.kind for decision in after.decisions] == [ReviewDecisionKind.APPROVE]


@pytest.mark.asyncio
async def test_a_new_commit_makes_earlier_approvals_outdated(
    content_module: ContentModule,
) -> None:
    reviews = content_module.reviews
    view, module, question = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id
    await reviews.decide(
        change_set,
        kind=ReviewDecisionKind.APPROVE,
        reviewed_head=view.diff.head,
        covered_items=frozenset({question, module}),
        comment="",
        actor=MODEL_CURATOR,
    )

    newer = await content_module.project_change_sets.commit_item_edits(
        change_set,
        expected_head=view.diff.head,
        edits=[
            ReplaceItem(
                item_id=module.item_id,
                content=_core(CORE.replace("ex:Monk", "ex:Monastic") + "ex:Abbey a owl:Class .\n"),
            )
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    review = await reviews.review_view(change_set, caller_covered=frozenset())

    assert newer.diff.head != view.diff.head
    assert set(review.summary.uncovered) == {module, question}
    assert (
        await _error_code(
            reviews.decide(
                change_set,
                kind=ReviewDecisionKind.REQUEST_CHANGES,
                reviewed_head=view.diff.head,
                covered_items=frozenset({module}),
                comment="Stale.",
                actor=MODEL_CURATOR,
            )
        )
        is ErrorCode.REVIEW_DECISION_STALE
    )


@pytest.mark.asyncio
async def test_a_logically_inconsistent_model_is_never_merged_even_with_an_acknowledgement(
    content_module: ContentModule,
) -> None:
    # Q-40 (decided 2026-10-20): logical inconsistency blocks; other findings need an
    # acknowledgement. A fictional monk who is also a monastery, two disjoint classes.
    reviews = content_module.reviews
    project, core = await _merged_base(content_module)
    inconsistent = _core(
        CORE
        + "ex:Monk owl:disjointWith ex:Monastery .\n"
        + "ex:gerold a ex:Monk , ex:Monastery .\n"
    )
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="A monk who is a monastery",
        edits=[ReplaceItem(item_id=core, content=inconsistent)],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    module = ItemLocation(kind=ProjectItemKind.ONTOLOGY_MODULE, item_id=core)
    reviewed = await reviews.review_view(view.record.change_set_id, caller_covered=frozenset())
    check_run = reviewed.change_set.check_run
    assert check_run is not None
    assert any(
        result.kind.value == "consistency" and result.status.value == "fail"
        for result in check_run.report.results
    )

    refused = await _error_code(
        reviews.merge(
            view.record.change_set_id,
            reviewed_head=view.diff.head,
            covered_items=frozenset({module}),
            acknowledgement=AcknowledgementRequest(
                check_run_id=check_run.check_run_id,
                conflict_check_id=(
                    reviewed.conflict_check.conflict_check_id
                    if reviewed.conflict_check is not None
                    else None
                ),
                note="Merging anyway.",
            ),
            reason="Approved.",
            actor=MODEL_CURATOR,
        )
    )

    assert refused is ErrorCode.MERGE_BLOCKED_BY_INCONSISTENCY
    after = await reviews.review_view(view.record.change_set_id, caller_covered=frozenset())
    assert after.change_set.record.state is not ChangeSetState.MERGED


@pytest.mark.asyncio
async def test_acknowledging_a_missing_check_run_never_merges_an_inconsistent_head(
    content_module: ContentModule,
) -> None:
    """R-3: a head no check ran on cannot show it is consistent, so acknowledging the
    missing run does not merge it: the merge checks the head first, and an inconsistent
    model is refused as at any checked head. Fictional: a monk who is also a monastery,
    committed where the write's checks did not run."""
    reviews = content_module.reviews
    project, core = await _merged_base(content_module)
    disjoint = CORE + "ex:Monk owl:disjointWith ex:Monastery .\n"
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Monks are no monasteries",
        edits=[ReplaceItem(item_id=core, content=_core(disjoint))],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    unchecked = await content_module.project_change_sets.commit_item_edits(
        view.record.change_set_id,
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

    refused = await _error_code(
        reviews.merge(
            view.record.change_set_id,
            reviewed_head=unchecked.diff.head,
            covered_items=frozenset({module}),
            acknowledgement=AcknowledgementRequest(
                check_run_id=None, conflict_check_id=None, note="No checks ran; merging anyway."
            ),
            reason="Approved.",
            actor=MODEL_CURATOR,
        )
    )

    assert refused is ErrorCode.MERGE_BLOCKED_BY_INCONSISTENCY
    after = await reviews.review_view(view.record.change_set_id, caller_covered=frozenset())
    assert after.change_set.record.state is ChangeSetState.OPEN


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", [ReviewDecisionKind.SCRAP, ReviewDecisionKind.REQUEST_CHANGES])
async def test_a_commit_after_the_head_check_is_never_scrapped_or_sent_back(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch, kind: ReviewDecisionKind
) -> None:
    """Spec: final review of the seed format: the proposer commits right after the decision
    checked the reviewed head. The newer head is neither scrapped nor sent back; the
    decision is refused and the change set stays open at the newer head."""
    view, module, _ = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id
    newer_heads = []
    transition = "scrap_change_set" if kind is ReviewDecisionKind.SCRAP else "send_back_change_set"
    original = getattr(ChangeSetService, transition)

    async def commit_first(self: ChangeSetService, *args: object, **kwargs: object) -> object:
        newer = await content_module.project_change_sets.commit_item_edits(
            change_set,
            expected_head=view.diff.head,
            edits=[
                ReplaceItem(
                    item_id=module.item_id,
                    content=_core(
                        CORE.replace("ex:Monk", "ex:Monastic") + "ex:Abbey a owl:Class .\n"
                    ),
                )
            ],
            actor=PROPOSER,
            run_checks=False,
            admit_pins=admit_any_pins,
        )
        newer_heads.append(newer.diff.head)
        return await original(self, *args, **kwargs)

    with monkeypatch.context() as interleaved:
        interleaved.setattr(ChangeSetService, transition, commit_first)
        refused = await _error_code(
            content_module.reviews.decide(
                change_set,
                kind=kind,
                reviewed_head=view.diff.head,
                covered_items=frozenset({module}),
                comment="Decided on the head that was reviewed.",
                actor=MODEL_CURATOR,
            )
        )

    assert refused is ErrorCode.CONTENT_VERSION_CONFLICT
    (newer_head,) = newer_heads
    after = await content_module.project_change_sets.change_set_view(change_set)
    assert after.record.state is ChangeSetState.OPEN
    assert after.diff.head == newer_head


@pytest.mark.asyncio
async def test_outcomes_are_published_and_a_review_subject_is_claimed_once(
    content_module: ContentModule, content_events: EventBus
) -> None:
    """ADR-0026-D3 and D4: module B tells others of a merge, not of an approval; the first
    review step to claim a change set keeps it."""
    published: list[ChangeSetOutcomeRecorded] = []

    async def record(event: ChangeSetOutcomeRecorded) -> None:
        published.append(event)

    reviews = content_module.reviews
    view, module, question = await _renaming_change_set(content_module)
    content_events.subscribe(ChangeSetOutcomeRecorded, record)
    change_set = view.record.change_set_id
    head = view.diff.head
    first, second = ThreadId.generate(), ThreadId.generate()
    subjects = content_module.review_subjects
    claimed = await subjects.claim(change_set, thread_id=first, step_key="review")
    assert (await subjects.claim(change_set, thread_id=second, step_key="review")) == claimed
    assert claimed.is_step(first, "review")
    shown = await reviews.review_view(change_set, caller_covered=frozenset())
    assert shown.subject == claimed, "the review page links the Thread step (ADR-0031 D4)"

    await reviews.decide(
        change_set,
        kind=ReviewDecisionKind.APPROVE,
        reviewed_head=head,
        covered_items=frozenset({question}),
        comment="",
        actor=QUESTION_CURATOR,
    )
    assert published == []
    await content_module.change_sets.merge_change_set(
        change_set, reviewed_head=head, actor=MODEL_CURATOR, reason="Fictional merge."
    )
    assert [event.change_set_id for event in published] == [change_set]
    del module


@pytest.mark.asyncio
async def test_a_sent_back_change_set_is_not_admitted_for_a_merge(
    content_module: ContentModule,
) -> None:
    """B's state machine refuses a merge from `sent_back` before any rule or write."""
    reviews = content_module.reviews
    view, module, _ = await _renaming_change_set(content_module)
    change_set = view.record.change_set_id
    head = view.diff.head
    await reviews.decide(
        change_set,
        kind=ReviewDecisionKind.REQUEST_CHANGES,
        reviewed_head=head,
        covered_items=frozenset({module}),
        comment="Rename the example too.",
        actor=MODEL_CURATOR,
    )
    refused = reviews.merge_admission(
        change_set,
        reviewed_head=head,
        covered_items=frozenset({module}),
        acknowledgement=None,
        reason="Fictional.",
        actor=MODEL_CURATOR,
    )
    assert await _error_code(refused) is ErrorCode.ILLEGAL_STATE_TRANSITION
