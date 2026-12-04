"""Spec: D6 fold (Johannes, 2026-11-03: "Consolidate in DMWs review for now"). A curator
folds competency questions at a change set's head into one: the kept question takes the
edited words, if any, and records each folded question with its import provenance; the
folded ones are removed. It is one commit at a new head (G-C1), which is checked again.
Questions the change set adds and those on its base fold alike. A CQ Manager re-import
doesn't bring a folded question back. Fictional questions only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import CompetencyQuestionVersion
from dmw.content.project.edit_operations import CreateItem, ReplaceItem
from dmw.content.project.item_contents import (
    CompetencyQuestionContent,
    FoldedQuestion,
    OntologyModuleContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.question_folds import QuestionFold
from dmw.content.project.question_provenance import QuestionProvenance
from dmw.content.versioning.ports import FileChangeKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.content.project.test_question_imports import EXPORT_DATE, FIXTURE
from tests.content.support import version_store_provider
from tests.fictional_ontologies import CORE_TURTLE
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.config import DmwSettings

PROPOSER: Final = UserId.generate()
CURATOR: Final = UserId.generate()
IMPORTED: Final = QuestionProvenance(export_date=date(2026, 10, 30), original_id="CQ-17")

pytestmark = pytest.mark.asyncio


def _question(
    words: str, provenance: QuestionProvenance | None = None
) -> CompetencyQuestionContent:
    return CompetencyQuestionContent(
        kind="competency_question",
        question=words,
        provenance=provenance,
        sparql=None,
        example_answer=None,
        expected_result=None,
        tags=(),
    )


@dataclass(frozen=True, slots=True)
class _Review:
    """A change set adding two drafts, on a base holding an imported question."""

    view: ChangeSetView
    base: ItemId
    reworded: ItemId
    named: ItemId


async def _review(content_module: ContentModule) -> _Review:
    project = ProjectId.generate()
    changes = content_module.project_change_sets
    base, reworded, named = ItemId.generate(), ItemId.generate(), ItemId.generate()
    merged = await changes.propose_change_set(
        project_id=project,
        title="The fictional base question",
        edits=[CreateItem(_question("Which fictional monks lived in Cloudvale?", IMPORTED), base)],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    await content_module.change_sets.merge_change_set(
        merged.record.change_set_id,
        reviewed_head=merged.diff.head,
        actor=CURATOR,
        reason="Reviewed the fictional question.",
    )
    view = await changes.propose_change_set(
        project_id=project,
        title="Drafted questions",
        edits=[
            CreateItem(_question("Who were Cloudvale's monks?"), reworded),
            CreateItem(_question("Name the monks of Cloudvale."), named),
            CreateItem(
                OntologyModuleContent(
                    kind="ontology_module", name="Fictional core", turtle=CORE_TURTLE
                )
            ),
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )
    return _Review(view=view, base=base, reworded=reworded, named=named)


async def _kept(
    content_module: ContentModule, view: ChangeSetView, item_id: ItemId
) -> CompetencyQuestionContent:
    (item,) = (item for item in view.diff.items if item.item_id == item_id)
    assert item.new is not None
    opened = await content_module.project_content.open_item(item.new)
    assert isinstance(opened, CompetencyQuestionVersion)
    return opened.content


async def test_a_fold_keeps_one_question_with_new_words_and_removes_the_others(
    content_module: ContentModule, settings: DmwSettings
) -> None:
    review = await _review(content_module)

    folded = await content_module.project_change_sets.fold_questions(
        review.view.record.change_set_id,
        fold=QuestionFold(
            keep=review.reworded,
            fold=(review.base, review.named),
            question="Which fictional monks lived in Cloudvale, by name?",
        ),
        reviewed_head=review.view.diff.head,
        actor=CURATOR,
        comment="The same question three times.",
        client_key="fold-once",
    )

    head = folded.diff.head
    assert head != review.view.diff.head
    changes = {item.item_id: item.change for item in folded.diff.items}
    assert review.named not in changes, "a folded draft leaves the diff"
    assert changes[review.base] is FileChangeKind.REMOVED, "a folded base question is removed"
    kept = await _kept(content_module, folded, review.reworded)
    assert kept.question == "Which fictional monks lived in Cloudvale, by name?"
    assert kept.folded == (
        FoldedQuestion(
            item_id=str(review.base),
            question="Which fictional monks lived in Cloudvale?",
            provenance=IMPORTED,
        ),
        FoldedQuestion(item_id=str(review.named), question="Name the monks of Cloudvale."),
    )
    assert folded.check_run is not None, "the new head is checked again"
    assert folded.check_run.version.commit == head
    assert folded.record.last_keyed_commit is not None
    assert folded.record.last_keyed_commit.client_key == "fold-once"
    assert folded.record.last_keyed_commit.head == head
    store = version_store_provider(settings.content.repositories_root_directory).open(
        folded.record.collection_id
    )
    commit = store.commit_summary(head)
    assert commit is not None
    assert commit.author == CURATOR
    for named in (str(review.reworded), str(review.base), str(review.named)):
        assert named in commit.message
    assert "The same question three times." in commit.message


async def test_a_question_folded_again_brings_its_own_folds_along(
    content_module: ContentModule,
) -> None:
    review = await _review(content_module)
    changes = content_module.project_change_sets
    first = await changes.fold_questions(
        review.view.record.change_set_id,
        fold=QuestionFold(keep=review.reworded, fold=(review.named,)),
        reviewed_head=review.view.diff.head,
        actor=CURATOR,
    )
    assert (await _kept(content_module, first, review.reworded)).question == (
        "Who were Cloudvale's monks?"
    ), "without new words the kept question keeps its own"

    second = await changes.fold_questions(
        review.view.record.change_set_id,
        fold=QuestionFold(keep=review.base, fold=(review.reworded,)),
        reviewed_head=first.diff.head,
        actor=CURATOR,
    )

    kept = await _kept(content_module, second, review.base)
    assert [entry.item_id for entry in kept.folded] == [str(review.reworded), str(review.named)]
    assert kept.provenance == IMPORTED


async def test_a_refused_fold_changes_nothing(content_module: ContentModule) -> None:
    review = await _review(content_module)
    change_set_id = review.view.record.change_set_id
    head = review.view.diff.head
    (module,) = (
        item.item_id
        for item in review.view.diff.items
        if item.kind is ProjectItemKind.ONTOLOGY_MODULE
    )
    refusals = [
        (QuestionFold(keep=ItemId.generate(), fold=(review.named,)), "keep"),
        (QuestionFold(keep=review.reworded, fold=(ItemId.generate(),)), "fold"),
        (QuestionFold(keep=review.reworded, fold=(module,)), "fold"),
        (QuestionFold(keep=module, fold=(review.named,)), "keep"),
    ]
    for fold, field in refusals:
        with pytest.raises(DmwError) as refused:
            await content_module.project_change_sets.fold_questions(
                change_set_id, fold=fold, reviewed_head=head, actor=CURATOR
            )
        assert refused.value.code is ErrorCode.INVALID_VALUE, fold
        assert refused.value.details["field"] == field, fold

    with pytest.raises(DmwError) as stale:
        await content_module.project_change_sets.fold_questions(
            change_set_id,
            fold=QuestionFold(keep=review.reworded, fold=(review.named,)),
            reviewed_head=review.view.diff.base,
            actor=CURATOR,
        )
    assert stale.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    after = await content_module.project_change_sets.change_set_view(change_set_id)
    assert after.diff.head == head


async def test_a_re_import_does_not_bring_back_a_folded_question(
    content_module: ContentModule,
) -> None:
    project = ProjectId.generate()
    changes = content_module.project_change_sets
    csv = FIXTURE.read_text(encoding="utf-8")
    imported = await changes.propose_question_import(
        project_id=project, actor=PROPOSER, csv=csv, export_date=EXPORT_DATE
    )
    assert imported is not None
    first, second = (item.item_id for item in imported.diff.items)

    await changes.fold_questions(
        imported.record.change_set_id,
        fold=QuestionFold(keep=first, fold=(second,)),
        reviewed_head=imported.diff.head,
        actor=CURATOR,
    )

    again = await changes.propose_question_import(
        project_id=project, actor=PROPOSER, csv=csv, export_date=EXPORT_DATE
    )
    assert again is None, "the folded question's original ID counts as present"


async def test_an_edit_that_never_read_the_history_keeps_it(
    content_module: ContentModule,
) -> None:
    """Sol r1 S1 and its follow-up: an editor working from the MCP question card, which has
    neither `folded` nor `provenance`, replaces the kept question without them. Both stay, so
    a re-import still brings back neither the kept question nor the folded one."""
    project = ProjectId.generate()
    changes = content_module.project_change_sets
    csv = FIXTURE.read_text(encoding="utf-8")
    imported = await changes.propose_question_import(
        project_id=project, actor=PROPOSER, csv=csv, export_date=EXPORT_DATE
    )
    assert imported is not None
    first, second = (item.item_id for item in imported.diff.items)
    folded = await changes.fold_questions(
        imported.record.change_set_id,
        fold=QuestionFold(keep=first, fold=(second,)),
        reviewed_head=imported.diff.head,
        actor=CURATOR,
    )
    kept = await _kept(content_module, folded, first)

    edited = await changes.commit_item_edits(
        imported.record.change_set_id,
        expected_head=folded.diff.head,
        edits=[
            ReplaceItem(
                first,
                kept.model_copy(
                    update={
                        "question": "Which fictional dragons live in Cloudvale?",
                        "folded": (),
                        "provenance": None,
                    }
                ),
            )
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )

    after = await _kept(content_module, edited, first)
    assert after.question == "Which fictional dragons live in Cloudvale?"
    assert after.folded == kept.folded
    assert after.provenance == kept.provenance
    again = await changes.propose_question_import(
        project_id=project, actor=PROPOSER, csv=csv, export_date=EXPORT_DATE
    )
    assert again is None, "both original IDs still count as present"
