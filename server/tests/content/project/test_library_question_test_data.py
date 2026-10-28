"""Spec: a pinned library's questions check every project that pins it (process-governance.md
PG-5, checks.md TA-2), and a question that names test data is asked over that data (X-05).
So the test data travels with the question: the library, a project pinning it and a project
reaching it through another library all answer it the same way. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.project import (
    BooleanExpectedResult,
    CompetencyQuestionContent,
    CreateItem,
    FewShotExampleContent,
    ProjectItemKind,
)
from dmw.kernel.checks import CheckKind, CheckStatus, InferenceMode
from dmw.kernel.ids import ProjectId
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import bindings_artifact, merged
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES

if TYPE_CHECKING:
    from dmw.content import ContentModule

QUESTION: Final = "Is the fictional monk of the test data a monk?"


async def _library_with_a_fixture_question(content: ContentModule) -> tuple[ProjectId, str]:
    """A library holding conforming test data and a question asked over it; returns the
    library and the question's version."""
    library = ProjectId.generate()
    fixture = FewShotExampleContent(
        kind="few_shot_example",
        name="A fictional monk",
        input_text="Gerold, a fictional monk.",
        source=None,
        output_turtle=PREFIXES + "ex:gerold a ex:Monk .",
        notes="",
        tags=(),
        expected_violations=(),
    )
    view = await merged(
        content,
        library,
        [CreateItem(bindings_artifact(ModuleKind.LIBRARY)), CreateItem(fixture)],
    )
    fixture_id = new_reference(view, ProjectItemKind.FEW_SHOT_EXAMPLE, fixture.name).split("@")[0]
    view = await merged(
        content,
        library,
        [
            CreateItem(
                CompetencyQuestionContent(
                    kind="competency_question",
                    question=QUESTION,
                    sparql=f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\nASK {{ ex:gerold a ex:Monk }}",
                    example_answer=None,
                    expected_result=BooleanExpectedResult(kind="boolean", value=True),
                    inference=InferenceMode.NONE,
                    test_data=fixture_id,
                    tags=(),
                )
            )
        ],
    )
    return library, new_reference(view, ProjectItemKind.COMPETENCY_QUESTION, QUESTION)


async def _pinning(content: ContentModule, module: ModuleKind, library: ProjectId) -> ProjectId:
    """A new project of kind `module` that pins `library` at its latest version."""
    project = ProjectId.generate()
    pins = {str(library): str(await content.project_content.latest_version(library))}
    await merged(content, project, [CreateItem(bindings_artifact(module, libraries=pins))])
    return project


@pytest.mark.asyncio
async def test_a_library_question_runs_on_its_test_data_wherever_the_library_is_pinned(
    content_module: ContentModule,
) -> None:
    content = content_module
    library, question = await _library_with_a_fixture_question(content)
    direct = await _pinning(content, ModuleKind.PROJECT, library)
    between = await _pinning(content, ModuleKind.LIBRARY, library)
    transitive = await _pinning(content, ModuleKind.PROJECT, between)

    for project in (library, direct, transitive):
        version = await content.project_content.latest_version(project)
        report = (await content.project_change_sets.model_version_checks(version)).model
        (result,) = (
            result for result in report.results if result.kind is CheckKind.COMPETENCY_QUESTION
        )
        assert (result.check_id, result.status) == (question, CheckStatus.PASSED), result
