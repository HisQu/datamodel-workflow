"""Test data a process question is asked over (X-05; process-governance.md PG-4, as built by
library-kinds): it belongs to the process graph's checks. The model's checks keep it only if a
model question names it too, and a change to it alone runs the process checks again.
Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import CheckedItemFile, version_checks
from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    FewShotExampleContent,
    ProjectItemKind,
    ReplaceItem,
    SolutionsExpectedResult,
)
from dmw.kernel.checks import CheckKind, CheckStatus, InferenceMode
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.json_forms.readable import readable_json_bytes
from tests.content.fictional_definitions import new_reference
from tests.content.process.library_derivation_support import merged, proposed
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES

if TYPE_CHECKING:
    from dmw.content import ContentModule

EXAMPLE_ID: Final = ItemId.generate()
QUERY: Final = f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\nSELECT ?monk WHERE {{ ?monk a ex:Monk }}"


def _example(turtle: str = "ex:gerold a ex:Monk .") -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name="A fictional monk",
        input_text="Gerold, a fictional monk.",
        source=None,
        output_turtle=PREFIXES + turtle,
        notes="",
        tags=(),
        expected_violations=(),
    )


def _question(graph: str, test_data: str) -> CompetencyQuestionContent:
    return CompetencyQuestionContent.model_validate(
        {
            "kind": "competency_question",
            "question": f"Which fictional monks are there ({graph})?",
            "sparql": QUERY,
            "example_answer": None,
            "expected_result": None,
            "inference": InferenceMode.NONE,
            "graph": graph,
            "test_data": test_data,
            "tags": [],
        }
    )


def _file(kind: ProjectItemKind, item_id: ItemId, data: dict[str, object]) -> CheckedItemFile:
    return CheckedItemFile(
        kind=kind,
        item_id=item_id,
        reference=str(item_id),
        content=readable_json_bytes({**data, "item_id": str(item_id)}),
    )


def _model_test_data(*graphs: str) -> list[str]:
    """The test data the model's request checks, for questions on `graphs` naming it."""
    example = _file(
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        EXAMPLE_ID,
        {"format": "dmw-few-shot-example/1", **_example().model_dump(mode="json")},
    )
    questions = (
        _file(
            ProjectItemKind.COMPETENCY_QUESTION,
            ItemId.generate(),
            {
                "format": "dmw-competency-question/1",
                **_question(graph, str(EXAMPLE_ID)).model_dump(mode="json", exclude={"kind"}),
            },
        )
        for graph in graphs
    )
    request = version_checks((example, *questions)).model_request()
    return [check.check_id for check in request.test_data_checks]


def test_test_data_only_a_process_question_names_is_no_part_of_the_models_checks() -> None:
    """Sol r1 (library-kinds): the model's shapes would check the process graph's test data;
    data a model question also names stays, so that question can still run."""
    assert _model_test_data("process") == []
    assert _model_test_data("process", "model") == [str(EXAMPLE_ID)]
    assert _model_test_data() == [str(EXAMPLE_ID)], "unnamed test data is the model's (X-05)"


@pytest.mark.asyncio
async def test_a_change_to_process_test_data_alone_runs_the_process_checks(
    content_module: ContentModule,
) -> None:
    """Sol r1 (library-kinds): a change set that only edits the test data a process question
    is asked over gets the process checks, which ask the question over the edited data."""
    content = content_module
    project = ProjectId.generate()
    view = await merged(content, project, [CreateItem(_example())])
    example = new_reference(view, ProjectItemKind.FEW_SHOT_EXAMPLE, "A fictional monk")
    example_id = ItemId.parse(example.split("@")[0])
    question = _question("process", str(example_id)).model_copy(
        update={
            "expected_result": SolutionsExpectedResult.model_validate(
                {
                    "kind": "solutions",
                    "variables": ["monk"],
                    "rows": [[f"<{FICTIONAL_NAMESPACE}gerold>"]],
                }
            )
        }
    )
    await merged(content, project, [CreateItem(question)])

    edited = await proposed(
        content, project, [ReplaceItem(example_id, _example("ex:hugo a ex:Monk ."))]
    )

    run = edited.check_run
    assert run is not None
    assert run.process_report is not None, "the test data's edit runs the process checks"
    (answer,) = (
        result
        for result in run.process_report.results
        if result.kind is CheckKind.COMPETENCY_QUESTION
    )
    assert answer.status is CheckStatus.FAILED, "asked over the edited data, Gerold is gone"
