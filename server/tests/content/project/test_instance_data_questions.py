"""A Run's check of its extraction asks the data model version's competency questions (K-9;
Johannes, 30 Nov: which questions are answered on real extractions). Each is asked without
its expected answer, which is fixed for the version's own examples, and reads answered,
unanswered or not runnable. None of them gates: the acceptance gate's verdict stays the
shapes' and the reasoning's. Fictional data model, questions and extraction only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import (
    AtLeastOneSolutionExpectedResult,
    BooleanExpectedResult,
    CompetencyQuestionContent,
    CreateItem,
    OntologyModuleContent,
    SolutionsExpectedResult,
)
from dmw.kernel.checks import CheckKind, CheckStatus, QuestionAnswer, question_answer
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.services.change_sets.instance_data import CheckedInstanceData

EX: Final = FICTIONAL_NAMESPACE
MODEL: Final = (
    PREFIXES
    + """
ex:Person a owl:Class ; rdfs:label "Person"@en .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en .
ex:livesIn a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Monastery .
ex:name a owl:DatatypeProperty ; rdfs:domain ex:Person .
"""
)
SPARQL_PREFIX: Final = f"PREFIX ex: <{EX}>\n"
EXTRACTION: Final = 'entity:ada a ex:Person ; ex:name "Ada" .'
"""One named person, and no monastery."""

pytestmark = pytest.mark.asyncio


def _question(
    question: str,
    sparql: str | None,
    expected: AtLeastOneSolutionExpectedResult
    | BooleanExpectedResult
    | SolutionsExpectedResult
    | None,
) -> CreateItem:
    return CreateItem(
        CompetencyQuestionContent(
            kind="competency_question",
            question=question,
            sparql=None if sparql is None else SPARQL_PREFIX + sparql,
            example_answer=None,
            expected_result=expected,
            tags=(),
        )
    )


async def _checked(
    content_module: ContentModule, *, version_questions: bool
) -> CheckedInstanceData:
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add the fictional data model and its questions",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=MODEL)),
            # Its expected row is another person, as its own example holds: never this data's.
            _question(
                "Which persons are there?",
                "SELECT ?person WHERE { ?person a ex:Person }",
                SolutionsExpectedResult(
                    kind="solutions", variables=("person",), rows=((f"<{EX}fictive>",),)
                ),
            ),
            _question(
                "Which monasteries are there?",
                "SELECT ?house WHERE { ?house a ex:Monastery }",
                AtLeastOneSolutionExpectedResult(kind="at_least_one_solution"),
            ),
            _question(
                "Is anyone named?",
                "ASK { ?person ex:name ?name }",
                BooleanExpectedResult(kind="boolean", value=False),
            ),
            # One row for Ada, binding nothing: she lives nowhere the data says.
            _question(
                "Where do the persons live?",
                "SELECT ?house WHERE { ?person a ex:Person "
                "OPTIONAL { ?person ex:livesIn ?house } }",
                None,
            ),
            _question("Who founded the monastery?", None, None),
        ],
        actor=UserId.generate(),
        admit_pins=admit_any_pins,
    )
    version = CollectionVersionRef(collection_id=view.record.collection_id, commit=view.diff.head)
    return await content_module.instance_data.check(
        version,
        prefixes=f"@prefix ex: <{EX}> .\n",
        statements=[EXTRACTION],
        version_questions=version_questions,
    )


async def test_each_question_reads_answered_unanswered_or_not_runnable_and_none_gates(
    content_module: ContentModule,
) -> None:
    checked = await _checked(content_module, version_questions=True)

    assert checked.report is not None
    questions = {
        result.title: result
        for result in checked.report.results
        if result.kind is CheckKind.COMPETENCY_QUESTION
    }
    assert {title: question_answer(result) for title, result in questions.items()} == {
        "Which persons are there?": QuestionAnswer.ANSWERED,
        "Which monasteries are there?": QuestionAnswer.UNANSWERED,
        "Is anyone named?": QuestionAnswer.ANSWERED,
        "Where do the persons live?": QuestionAnswer.UNANSWERED,
        "Who founded the monastery?": QuestionAnswer.NOT_RUNNABLE,
    }
    # Their expected answers are not compared, so a different row or none fails nothing.
    assert all(result.status is not CheckStatus.FAILED for result in questions.values())
    assert questions["Which persons are there?"].summary == "This data gives 1 answer."
    assert questions["Which monasteries are there?"].summary == "This data gives no answer."
    assert checked.status is CheckStatus.PASSED
    assert checked.problems == ()


async def test_without_the_versions_questions_none_is_asked(
    content_module: ContentModule,
) -> None:
    """A submission's and an acceptance's check ask none: they gate, and questions never do."""
    checked = await _checked(content_module, version_questions=False)

    assert checked.report is not None
    assert all(
        result.kind is not CheckKind.COMPETENCY_QUESTION for result in checked.report.results
    )


async def test_the_questions_leave_the_gates_own_results_as_they_are(
    content_module: ContentModule,
) -> None:
    """They run apart from the gate: a refusal of their run, or a context graph they cannot
    read, changes nothing the gate reports (Sol round 1 of cq-over-extraction)."""
    gate = await _checked(content_module, version_questions=False)
    asked = await _checked(content_module, version_questions=True)

    assert gate.report is not None
    assert asked.report is not None
    checks = [r for r in asked.report.results if r.kind is not CheckKind.COMPETENCY_QUESTION]
    assert [(r.kind, r.status, r.summary) for r in checks] == [
        (r.kind, r.status, r.summary) for r in gate.report.results
    ]
