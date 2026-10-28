"""The checks of a merged model version, outside any change set (FR-MODEL-4): the Data model
page's Checks tab. Fictional ontology and question only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    ExpectedViolation,
    FewShotExampleContent,
    OntologyModuleContent,
    ProjectItemKind,
    ShapesContent,
    SolutionsExpectedResult,
)
from dmw.kernel.checks import CheckKind, CheckStatus
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

AUTHOR: Final = UserId.generate()
CORE: Final = PREFIXES + 'ex:Monk a owl:Class ; rdfs:label "Monk"@en .\n'
MONK_QUERY: Final = f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\nSELECT ?monk WHERE {{ ?monk a ex:Monk }}"
MONK_NAME_SHAPES: Final = (
    PREFIXES
    + "ex:MonkShape a sh:NodeShape ; sh:targetClass ex:Monk ;\n"
    + "    sh:property [ sh:path ex:name ; sh:minCount 1 ] .\n"
)


@pytest.mark.asyncio
async def test_a_merged_model_version_is_checked_as_a_whole_and_named_exactly(
    content_module: ContentModule,
) -> None:
    content = content_module
    project = ProjectId.generate()
    question = CompetencyQuestionContent(
        kind="competency_question",
        question="Which monks are there?",
        sparql=MONK_QUERY,
        example_answer=None,
        expected_result=None,
        tags=(),
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE)),
            CreateItem(question),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    version = await content.project_content.latest_version(project)

    report = await content.project_change_sets.model_version_checks(version)

    asked = next(
        item for item in view.diff.items if item.kind is ProjectItemKind.COMPETENCY_QUESTION
    )
    question_checks = [
        result for result in report.results if result.kind is CheckKind.COMPETENCY_QUESTION
    ]
    assert [VersionRef.parse(result.check_id).item_id for result in question_checks] == [
        asked.item_id
    ]
    assert any(result.kind is CheckKind.CONSISTENCY for result in report.results)
    # A model version never changes: a second look reads the kept report, it does not run again.
    assert await content.project_change_sets.model_version_checks(version) is report


@pytest.mark.asyncio
async def test_every_question_and_test_data_of_a_version_is_checked_by_name(
    content_module: ContentModule,
) -> None:
    # Spec: H-01: every question is a check, and passes only by its expected answer; X-05:
    # an example with expected violations is test data, checked alone, never with the other
    # examples, and a question may be asked over it.
    content = content_module
    project = ProjectId.generate()
    nameless = FewShotExampleContent(
        kind="few_shot_example",
        name="A monk without a name",
        input_text="A fictional monk whose name the entry leaves out.",
        source=None,
        output_turtle=PREFIXES + "ex:gerold a ex:Monk .",
        notes="",
        tags=(),
        expected_violations=(
            ExpectedViolation(
                focus=f"<{FICTIONAL_NAMESPACE}gerold>", rule="sh:MinCountConstraintComponent"
            ),
        ),
    )
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="A fictional model with test data",
        edits=[
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE)),
            CreateItem(
                ShapesContent(kind="shapes", name="Monks have names", turtle=MONK_NAME_SHAPES)
            ),
            CreateItem(
                FewShotExampleContent(
                    kind="few_shot_example",
                    name="A named monk",
                    input_text="Ulrich, a fictional monk.",
                    source=None,
                    output_turtle=PREFIXES + 'ex:ulrich a ex:Monk ; ex:name "Ulrich" .',
                    notes="",
                    tags=(),
                )
            ),
            CreateItem(nameless),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Base."
    )
    example_id = next(item.item_id for item in view.diff.items if item.name == nameless.name)
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Questions",
        edits=[
            CreateItem(_question("Which monks are there?", None)),
            CreateItem(
                _question(
                    "Which monks does the test data name?",
                    MONK_QUERY,
                    test_data=str(example_id),
                    expected=SolutionsExpectedResult(
                        kind="solutions",
                        variables=("monk",),
                        rows=((f"<{FICTIONAL_NAMESPACE}gerold>",),),
                    ),
                )
            ),
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Questions."
    )

    report = await content.project_change_sets.model_version_checks(
        await content.project_content.latest_version(project)
    )

    by_title = {result.title: result for result in report.results if result.title is not None}
    assert by_title["Monks have names"].status is CheckStatus.PASSED
    assert by_title["A monk without a name"].status is CheckStatus.PASSED
    assert by_title["Which monks are there?"].status is CheckStatus.NOT_CHECKED
    assert by_title["Which monks does the test data name?"].status is CheckStatus.PASSED


def _question(
    question: str,
    sparql: str | None,
    *,
    test_data: str | None = None,
    expected: SolutionsExpectedResult | None = None,
) -> CompetencyQuestionContent:
    return CompetencyQuestionContent(
        kind="competency_question",
        question=question,
        sparql=sparql,
        example_answer=None,
        expected_result=expected,
        test_data=test_data,
        tags=(),
    )
