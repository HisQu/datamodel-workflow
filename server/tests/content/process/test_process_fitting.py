"""What fits (ADR-0032 D3, D7; built provisionally, awaiting acceptance): a Workflow derives
its start inputs from what its steps read, starts from a context only when that context
fills them, and `prepare` says where each value comes from and why Run is disabled.
Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.declarations.fitting import (
    AvailableKind,
    DisabledCode,
    ValueSource,
    WantedOutput,
    gives,
    readiness,
    value_fits,
    workflow_eligible,
)
from dmw.content.process.declarations.form_schema import form_schema
from dmw.content.process.declarations.model import OutputDeclaration, WorkflowInputDeclaration
from dmw.content.process.value_kinds import ScalarDataKind, SubjectDataKind, ValueKind
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.public.project import CreateItem
from dmw.content.services.process.process_contracts import PrepareIntent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import fictional_library, pinning_project
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

DOCUMENT: Final = AvailableKind(kind=SubjectDataKind.DOCUMENT)

PASSAGES: Final = WorkflowInputDeclaration(
    name="subject",
    kinds=(SubjectDataKind.DOCUMENT, SubjectDataKind.SEGMENT),
    required=True,
    label="Subject",
    description="",
    segment_type="paragraph",
    destination="annotate.subject",
)
LIMIT: Final = WorkflowInputDeclaration(
    name="limit",
    kinds=(ScalarDataKind.INTEGER,),
    required=True,
    label="Limit",
    description="",
    destination="match.limit",
)


def test_a_document_or_a_segment_of_the_named_type_fills_a_subject() -> None:
    assert workflow_eligible((PASSAGES,), (), (DOCUMENT,), None)
    paragraph = AvailableKind(kind=SubjectDataKind.SEGMENT, segment_type="paragraph")
    row = AvailableKind(kind=SubjectDataKind.SEGMENT, segment_type="row")
    assert workflow_eligible((PASSAGES,), (), (paragraph,), None)
    assert not workflow_eligible((PASSAGES,), (), (row,), None)
    assert not workflow_eligible((PASSAGES,), (), (), None)


def test_started_from_a_document_only_workflows_that_take_one_are_offered() -> None:
    assert workflow_eligible((LIMIT,), (), (), None)
    assert not workflow_eligible((LIMIT,), (), (DOCUMENT,), None)


def test_an_item_of_a_kind_is_given_by_a_change_set_that_may_hold_it() -> None:
    proposal = OutputDeclaration(
        name="result", kind=ValueKind.CHANGE_SET, item_kinds=(ProjectItemKind.PROMPT,)
    )
    prompt = WantedOutput(kind=ValueKind.ITEM, item_kind=ProjectItemKind.PROMPT)
    assert gives((proposal,), prompt)
    assert not gives((proposal,), WantedOutput(kind=ValueKind.ITEM, item_kind=ProjectItemKind.TOOL))


def test_values_come_from_the_most_specific_source_and_reasons_are_codes() -> None:
    inputs = (PASSAGES, LIMIT)
    stepped = readiness(inputs, (DOCUMENT,), {}, {"match.limit": 5})
    assert [(item.source, item.value) for item in stepped.inputs] == [
        (ValueSource.CONTEXT, None),
        (ValueSource.STEP_DEFAULT, 5),
    ]
    assert stepped.ready

    with_workflow_default = (PASSAGES, LIMIT.model_copy(update={"default": 7}))
    run = readiness(with_workflow_default, (DOCUMENT,), {"limit": 9}, {"match.limit": 5})
    assert [item.source for item in run.inputs] == [ValueSource.CONTEXT, ValueSource.RUN_VALUE]
    assert run.inputs[1].default == 7

    blocked = readiness(inputs, (), {"limit": "many", "other": 1}, {})
    assert [(reason.code, reason.input) for reason in blocked.reasons] == [
        (DisabledCode.UNKNOWN_INPUT, "other"),
        (DisabledCode.MISSING_CONTEXT, "subject"),
        (DisabledCode.INVALID_VALUE, "limit"),
    ]
    assert blocked.reasons[1].kinds == PASSAGES.kinds
    assert form_schema(blocked.inputs)["required"] == ["subject"]


def test_a_value_fits_its_kinds() -> None:
    assert value_fits(LIMIT, 3)
    assert not value_fits(LIMIT, value=True)
    text = LIMIT.model_copy(update={"kinds": (ValueKind.TEXT,)})
    assert value_fits(text, "A fictional note.")
    assert not value_fits(text, 3)


@pytest.mark.asyncio
async def test_prepare_offers_a_library_workflow_from_a_document(
    content_module: ContentModule,
) -> None:
    library, version, _annotate, flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)
    contracts = content_module.process_contracts

    listing = await contracts.list_workflows(latest, text_filter=None)
    (entry,) = listing.workflows
    (subject,) = entry.declarations.inputs
    assert (subject.name, subject.destination, subject.required) == (
        "subject",
        "annotate.subject",
        True,
    )

    def intent(available: tuple[AvailableKind, ...], workflow: str | None) -> PrepareIntent:
        return PrepareIntent(
            version=latest,
            available=available,
            wanted_output=None,
            workflow=None if workflow is None else VersionRef.parse(workflow),
            values={},
        )

    from_document = await contracts.prepare(intent((DOCUMENT,), None))
    (prepared,) = from_document.workflows
    assert prepared.readiness.ready
    assert prepared.readiness.inputs[0].source is ValueSource.CONTEXT

    assert (await contracts.prepare(intent((), None))).workflows == ()
    (picked,) = (await contracts.prepare(intent((), flow))).workflows
    assert [reason.code for reason in picked.readiness.reasons] == [DisabledCode.MISSING_CONTEXT]


@pytest.mark.asyncio
async def test_prepare_names_no_workflow_of_a_library_draft(
    content_module: ContentModule,
) -> None:
    """A reader of the project must not see a Workflow the library stores after the pinned
    commit, here a draft, through `prepare` (JD-2, M-3)."""
    library, version, _annotate, flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)
    pinned_flow = await content_module.process_items.open_workflow(VersionRef.parse(flow))
    draft_flow = pinned_flow.model_copy(update={"name": "Fictional draft Workflow"})
    draft = await content_module.project_change_sets.propose_change_set(
        project_id=library,
        title="Fictional draft",
        edits=[CreateItem(draft_flow)],
        actor=UserId.generate(),
        admit_pins=admit_any_pins,
    )
    drafted = new_reference(draft, ProjectItemKind.WORKFLOW, draft_flow.name)

    with pytest.raises(DmwError) as refused:
        await content_module.process_contracts.prepare(
            PrepareIntent(
                version=latest,
                available=(),
                wanted_output=None,
                workflow=VersionRef.parse(drafted),
                values={},
            )
        )
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
