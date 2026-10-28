"""How a step reads the project's competency questions (GR §4, H-01): each with the reference
an answer can name, and, with SPARQL, the answer its check compares. Fictional questions."""

from __future__ import annotations

from dmw.content.public.project import CompetencyQuestionContent, SolutionsExpectedResult
from dmw.threads.preparation.rendering import competency_question_levels


def _question(text: str, *, expected: SolutionsExpectedResult | None) -> CompetencyQuestionContent:
    return CompetencyQuestionContent(
        kind="competency_question",
        question=text,
        sparql="SELECT ?monk WHERE { ?monk a <http://example.invalid/fictional#Monk> }",
        example_answer=None,
        expected_result=expected,
        test_data="01a15806-d722-75c5-a78e-28b2e4fc8035" if expected is not None else None,
        tags=("model-gap",),
    )


def test_each_question_shows_its_reference_and_what_its_check_compares() -> None:
    gerold = SolutionsExpectedResult(
        kind="solutions",
        variables=("monk",),
        rows=(("<http://example.invalid/fictional#gerold>",),),
    )
    full, without_sparql, _ = competency_question_levels(
        (
            ("q1@a", _question("Which fictional monks are there?", expected=gerold)),
            ("q2@b", _question("Which fictional monks pray?", expected=None)),
        ),
        include_sparql=True,
    )

    assert "1. Which fictional monks are there? [q1@a] (tags: model-gap)" in full
    assert '"variables":["monk"]' in full
    assert "on test data 01a15806-d722-75c5-a78e-28b2e4fc8035" in full
    assert "Expected: nothing yet, so the question is not checked" in full
    assert "[q2@b]" in without_sparql
    assert "Expected:" not in without_sparql
