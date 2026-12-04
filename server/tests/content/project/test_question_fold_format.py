"""Spec: D6 fold (Johannes, 2026-11-03: "Consolidate in DMWs review for now"). A kept
question records the questions folded into it, each with its import provenance, so a CQ
Manager re-import doesn't bring them back. The record is written only when it is not empty,
so every stored question keeps its bytes. A fold names one kept question and at least one
other. Fictional questions only."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Final

import pytest

from dmw.content.project.competency_question_files import (
    COMPETENCY_QUESTION_FORMAT,
    parse_competency_question,
    serialise_competency_question,
)
from dmw.content.project.item_contents import (
    MAXIMUM_FOLDED_QUESTIONS,
    CompetencyQuestionContent,
    FoldedQuestion,
)
from dmw.content.project.question_folds import QuestionFold, with_kept_history
from dmw.content.project.question_provenance import QuestionProvenance
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId

SEED: Final = Path(__file__).parents[3] / "seed"
KEPT: Final = ItemId.generate()
FOLDED: Final = ItemId.generate()
OTHER: Final = ItemId.generate()


def _stored_questions() -> list[Path]:
    """Every question file the seeds store, history snapshots aside (another format)."""
    return sorted(
        path
        for path in SEED.rglob("competency-questions/*.json")
        if COMPETENCY_QUESTION_FORMAT.encode() in path.read_bytes()
    )


def test_stored_questions_keep_their_bytes() -> None:
    stored = _stored_questions()
    assert len(stored) > 30, "the seeds hold the questions this guards"
    for path in stored:
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        question = parse_competency_question(raw)
        assert question.content.folded == ()
        assert serialise_competency_question(question.item_id, question.content) == raw, path


def test_a_kept_question_stores_what_was_folded_into_it() -> None:
    imported = QuestionProvenance(export_date=date(2026, 10, 30), original_id="CQ-17")
    kept = CompetencyQuestionContent(
        kind="competency_question",
        question="Which fictional monks lived in Cloudvale?",
        sparql=None,
        example_answer=None,
        expected_result=None,
        tags=(),
        folded=(
            FoldedQuestion(
                item_id=str(FOLDED), question="Who were Cloudvale's monks?", provenance=imported
            ),
            FoldedQuestion(item_id=str(OTHER), question="Name the monks of Cloudvale."),
        ),
    )

    stored = serialise_competency_question(KEPT, kept)

    assert parse_competency_question(stored).content == kept
    first, second = json.loads(stored)["folded"]
    assert first["provenance"]["original_id"] == "CQ-17"
    assert "provenance" not in second, "a question never imported has no provenance to keep"


@pytest.mark.parametrize(
    ("fold", "question", "field"),
    [
        ((), None, "fold"),
        ((FOLDED, KEPT), None, "fold"),
        ((FOLDED, FOLDED), None, "fold"),
        ((FOLDED,), "   ", "question"),
    ],
    ids=["nothing folded", "kept question folded", "question named twice", "blank words"],
)
def test_a_fold_names_one_kept_question_and_distinct_others(
    fold: tuple[ItemId, ...], question: str | None, field: str
) -> None:
    with pytest.raises(DmwError) as refused:
        QuestionFold(keep=KEPT, fold=fold, question=question)
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["field"] == field


def test_new_words_are_trimmed_as_a_question_is() -> None:
    fold = QuestionFold(keep=KEPT, fold=(FOLDED,), question="  Which monks?  ")
    assert fold.question == "Which monks?"


def _question_folding(*item_ids: ItemId) -> CompetencyQuestionContent:
    return CompetencyQuestionContent(
        kind="competency_question",
        question="Which fictional monks lived in Cloudvale?",
        sparql=None,
        example_answer=None,
        expected_result=None,
        tags=(),
        folded=tuple(
            FoldedQuestion(item_id=str(item_id), question="Who were Cloudvale's monks?")
            for item_id in item_ids
        ),
    )


def test_kept_folds_never_make_a_question_its_file_refuses() -> None:
    """Sol r2 S2: a replacement at the limit, plus the stored question's own fold, would
    write a file that no longer reads; it is refused instead."""
    stored = _question_folding(FOLDED)
    full = _question_folding(*(ItemId.generate() for _ in range(MAXIMUM_FOLDED_QUESTIONS)))

    with pytest.raises(DmwError) as refused:
        with_kept_history(full, stored)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["field"] == "folded"


def test_an_edit_that_never_read_the_provenance_keeps_it() -> None:
    """The MCP question card has no `provenance` either: a replacement without it keeps the
    stored question's, so a re-import still finds the question present."""
    imported = QuestionProvenance(export_date=date(2026, 10, 30), original_id="CQ-17")
    stored = _question_folding().model_copy(update={"provenance": imported})
    edited = _question_folding().model_copy(update={"question": "Which monks lived there?"})

    kept = with_kept_history(edited, stored)

    assert kept.provenance == imported
    assert kept.question == "Which monks lived there?"
