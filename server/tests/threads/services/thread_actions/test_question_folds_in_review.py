"""Spec: D6 fold (Johannes, 2026-11-03: "Consolidate in DMWs review for now"), through the
Thread step that decides the change set (ADR-0026-D6). While its `review_change_set` step
waits, a curator of every question kept or folded may fold them; the step keeps waiting and
then takes answers on the new head. The fold is B's commit, not a Run entry. Without a
waiting review, or from someone who doesn't curate every question, it is refused and nothing
changes. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.item_contents import CompetencyQuestionContent
from dmw.content.project.question_folds import QuestionFold
from dmw.content.public.project import CreateItem
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.content.versioning.ports import FileChangeKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, ItemId, UserId
from dmw.kernel.refs import GitObjectId
from tests.support import admit_any_pins
from tests.threads.process_support import Proposal
from tests.threads.services.thread_actions.test_change_set_reviews import (
    _answer,
    _review_waiting,
)

if TYPE_CHECKING:
    from dmw.content.public.project import ChangeSetView
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

KEPT_WORDS: Final = "Which fictional monks lived in Cloudvale?"
FOLDED_WORDS: Final = "Who were the fictional monks of Cloudvale?"


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


def _question(words: str) -> CompetencyQuestionContent:
    return CompetencyQuestionContent(
        kind="competency_question",
        question=words,
        sparql=None,
        example_answer=None,
        expected_result=None,
        tags=(),
    )


async def _questions_on_main(world: World) -> tuple[ItemId, ItemId]:
    """Two questions asking the same, merged before the reviewed change set is made."""
    kept, folded = ItemId.generate(), ItemId.generate()
    proposal = Proposal(world)
    proposal.view = await world.content.project_change_sets.propose_change_set(
        project_id=world.project_id,
        title="Fictional questions",
        edits=[
            CreateItem(_question(KEPT_WORDS), kept),
            CreateItem(_question(FOLDED_WORDS), folded),
        ],
        actor=world.host,
        admit_pins=admit_any_pins,
    )
    await proposal.merge()
    return kept, folded


async def _fold(
    world: World,
    change_set: ChangeSetId,
    head: str,
    *,
    questions: tuple[ItemId, ItemId],
    by: UserId,
) -> ChangeSetView:
    kept, folded = questions
    return await world.threads.change_set_reviews.fold_subject(
        change_set,
        fold=QuestionFold(keep=kept, fold=(folded,), question="Which monks lived in Cloudvale?"),
        reviewed_head=GitObjectId.parse(head),
        comment="Asked twice.",
        client_key=f"fold-{by}",
        actor=by,
    )


async def test_a_curator_folds_while_the_review_waits_and_then_answers_the_new_head(
    world: World,
) -> None:
    kept, folded = await _questions_on_main(world)
    loaded, request, reviewed = await _review_waiting(world)
    curator = UserId.generate()
    world.curation.curators.add(curator)
    change_set = ChangeSetId.parse(reviewed.change_set_id)

    view = await _fold(world, change_set, reviewed.head, questions=(kept, folded), by=curator)

    assert str(view.diff.head) != reviewed.head
    changes = {item.item_id: item.change for item in view.diff.items}
    assert changes[folded] is FileChangeKind.REMOVED
    assert changes[kept] is FileChangeKind.MODIFIED
    after = await world.threads.runner.load(loaded.thread.thread_id)
    assert after.view.last_number == loaded.view.last_number, "no Run entry: B's commit is it"
    assert after.view.open_human_step == loaded.view.open_human_step, "the review keeps waiting"
    await _answer(
        world, after, request, ReviewDecisionKind.APPROVE, str(view.diff.head), by=curator
    )


async def test_only_a_curator_of_every_question_may_fold(world: World) -> None:
    kept, folded = await _questions_on_main(world)
    _, _, reviewed = await _review_waiting(world)
    change_set = ChangeSetId.parse(reviewed.change_set_id)
    stranger, partial = UserId.generate(), UserId.generate()
    world.curation.curators.add(partial)
    world.curation.not_curated.add(folded)

    for actor in (stranger, partial):
        with pytest.raises(DmwError) as refused:
            await _fold(world, change_set, reviewed.head, questions=(kept, folded), by=actor)
        assert refused.value.code is ErrorCode.PERMISSION_DENIED

    view = await world.content.project_change_sets.change_set_view(change_set)
    assert str(view.diff.head) == reviewed.head


async def test_a_fold_needs_a_waiting_review_step(world: World) -> None:
    kept, folded = await _questions_on_main(world)
    curator = UserId.generate()
    world.curation.curators.add(curator)
    outside = await world.content.project_change_sets.propose_change_set(
        project_id=world.project_id,
        title="Made outside a Workflow",
        edits=[CreateItem(_question("Which fictional abbeys stood in Cloudvale?"))],
        actor=world.host,
        admit_pins=admit_any_pins,
    )
    loaded, request, reviewed = await _review_waiting(world)
    await _answer(
        world,
        loaded,
        request,
        ReviewDecisionKind.REQUEST_CHANGES,
        reviewed.head,
        by=curator,
        comment="Name the fictional abbots too.",
    )

    for change_set, head in (
        (outside.record.change_set_id, str(outside.diff.head)),
        (ChangeSetId.parse(reviewed.change_set_id), reviewed.head),
    ):
        with pytest.raises(DmwError) as refused:
            await _fold(world, change_set, head, questions=(kept, folded), by=curator)
        assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
        view = await world.content.project_change_sets.change_set_view(change_set)
        assert str(view.diff.head) == head
