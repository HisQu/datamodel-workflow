"""The checks of a merged model version, outside any change set (FR-MODEL-4): the status of
the version the Data model page shows, its process graph's checks beside the model's.
Fictional ontology and question only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    OntologyModuleContent,
    ProjectItemKind,
)
from dmw.kernel.checks import CheckKind
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

AUTHOR: Final = UserId.generate()
CORE: Final = PREFIXES + 'ex:Monk a owl:Class ; rdfs:label "Monk"@en .\n'
MONK_QUERY: Final = f"PREFIX ex: <{FICTIONAL_NAMESPACE}>\nSELECT ?monk WHERE {{ ?monk a ex:Monk }}"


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

    checks = await content.project_change_sets.model_version_checks(version)
    report = checks.model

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
    # Its process graph is checked too, consistency first (F72), under IDs of its own.
    assert [result.check_id for result in checks.process.results][:2] == [
        "process:consistency",
        "process:unsatisfiable_classes",
    ]
    # A model version never changes: a second look reads the kept report, it does not run again.
    again = await content.project_change_sets.model_version_checks(version)
    assert again.model is report
    assert again.process.results == checks.process.results
