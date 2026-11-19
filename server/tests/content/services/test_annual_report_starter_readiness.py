"""Spec: I-216 (ADR-0045, D2, D3, D9). The annual-report starter's data model, as the demo's
prepared layer makes it live, carries a known figure: its example is admitted, its question
finds the amount with its currency, scale and fiscal year there and nowhere else, and its
two negative controls report their violations. No passage is named yet, so the data model
is "not shown yet" ready until a project's people pick one in their own report (D9).
Fictional company and figures only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import RdfItemVersion
from dmw.content.public.project import (
    CreateItem,
    FewShotExampleContent,
    OntologyModuleContent,
    ProjectItemKind,
    ShapesContent,
)
from dmw.content.public.services import ReadinessCaseKind
from dmw.kernel.checks import CheckStatus, InferenceMode
from dmw.kernel.ids import ProjectId, UserId
from tests.seed.annual_reports_files import PREPARED_DIRECTORY, STARTER_DIRECTORY, loaded_items
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef

AUTHOR: Final = UserId.generate()
DATA_MODEL_KINDS: Final = {
    ProjectItemKind.ONTOLOGY_MODULE,
    ProjectItemKind.SHAPES,
    ProjectItemKind.COMPETENCY_QUESTION,
    ProjectItemKind.FEW_SHOT_EXAMPLE,
}


def _data_model_edits() -> list[CreateItem]:
    """The starter's and prepared layer's data-model items, as one change set creates them."""
    edits: list[CreateItem] = []
    for item in loaded_items(STARTER_DIRECTORY, PREPARED_DIRECTORY):
        version = item.version
        if version.kind not in DATA_MODEL_KINDS:
            continue
        if isinstance(version, RdfItemVersion):
            content = (
                OntologyModuleContent(
                    kind="ontology_module", name=version.name, turtle=version.turtle
                )
                if version.kind is ProjectItemKind.ONTOLOGY_MODULE
                else ShapesContent(
                    kind="shapes",
                    name=version.name,
                    turtle=version.turtle,
                    inference=version.inference or InferenceMode.NONE,
                )
            )
        else:
            content = version.content  # type: ignore[assignment]
        edits.append(CreateItem(content, item_id=version.reference.item_id))
    return edits


async def _starter_version(content: ContentModule) -> CollectionVersionRef:
    """A project whose data model is the starter's, merged as one change set."""
    project = ProjectId.generate()
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="The annual-report starter's data model",
        edits=_data_model_edits(),
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Seed."
    )
    return await content.project_content.latest_version(project)


@pytest.mark.asyncio
async def test_the_starter_holds_a_known_figure_that_waits_only_for_its_passage(
    content_module: ContentModule,
) -> None:
    content = content_module
    version = await _starter_version(content)
    checks = await content.project_change_sets.model_version_checks(version)

    readiness = await content.data_model_readiness.readiness(version, checks.model)

    by_kind = {
        kind: [(case.status, case.witness) for case in readiness.cases if case.kind is kind]
        for kind in ReadinessCaseKind
    }
    assert by_kind[ReadinessCaseKind.POSITIVE_EXAMPLE] == [(CheckStatus.PASSED, True)]
    assert by_kind[ReadinessCaseKind.QUESTION] == [(CheckStatus.PASSED, True)]
    assert by_kind[ReadinessCaseKind.NEGATIVE_EXAMPLE] == [(CheckStatus.PASSED, False)] * 2
    (evidence,) = (c for c in readiness.cases if c.kind is ReadinessCaseKind.EVIDENCE_REHEARSAL)
    assert (evidence.status, evidence.summary) == (
        CheckStatus.NOT_CHECKED,
        "Not tested: the example names no passage its text is quoted from.",
    )
    assert readiness.status is CheckStatus.NOT_CHECKED


@pytest.mark.asyncio
async def test_every_starter_example_states_only_what_admission_accepts(
    content_module: ContentModule,
) -> None:
    """ADR-0045 A7 and D8: the starter's convention once asked for an evidence triple the
    data model does not declare. Its examples now name individuals `entity:<local name>`
    and quote their passages instead, so the terms gate accepts each one."""
    content = content_module
    version = await _starter_version(content)
    outputs = {
        edit.content.name: edit.content.output_turtle
        for edit in _data_model_edits()
        if isinstance(edit.content, FewShotExampleContent)
    }

    refused = {
        name: (
            await content.instance_data.check_terms(version, prefixes="", statements=(turtle,))
        ).problems
        for name, turtle in outputs.items()
    }

    assert len(outputs) == 5
    assert refused == dict.fromkeys(outputs, ())
