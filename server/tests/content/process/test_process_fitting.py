"""What fits (ADR-0032 D3, D7; built provisionally, awaiting acceptance): a Workflow derives
its start inputs from what its steps read, starts from a context only when that context
fills them, and `prepare` says where each value comes from and why Run is disabled.
Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import core_types, item_class
from dmw.content.process.datatypes.type_refs import GivenType, TypeRef
from dmw.content.process.declarations.fitting import (
    DisabledCode,
    ValueSource,
    gives,
    readiness,
    value_fits,
    workflow_eligible,
)
from dmw.content.process.declarations.form_schema import form_schema
from dmw.content.process.declarations.model import OutputDeclaration, WorkflowInputDeclaration
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.public.project import CreateItem, ReplaceItem
from dmw.content.services.process.workflow_preparation import PrepareIntent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import (
    fictional_library,
    merged,
    pinning_project,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

TYPES: Final = core_types()
DOCUMENT: Final = GivenType(types=(BaseType.DOCUMENT.value,))

PASSAGES: Final = WorkflowInputDeclaration(
    name="subject",
    accepts=(
        TypeRef.of_base(BaseType.DOCUMENT),
        TypeRef(type=BaseType.SEGMENT.value, segment_type="paragraph"),
    ),
    required=True,
    label="Subject",
    description="",
    destination="annotate.subject",
)
LIMIT: Final = WorkflowInputDeclaration(
    name="limit",
    accepts=(TypeRef.of_base(BaseType.INTEGER),),
    required=True,
    label="Limit",
    description="",
    destination="match.limit",
)


def test_a_document_or_a_segment_of_the_named_type_fills_a_subject() -> None:
    def eligible(available: tuple[GivenType, ...]) -> bool:
        return workflow_eligible(
            (PASSAGES,), (), available, None, TYPES, first_step_inputs=(PASSAGES,)
        )

    assert eligible((DOCUMENT,))
    paragraph = GivenType(types=(BaseType.SEGMENT.value,), segment_type="paragraph")
    row = GivenType(types=(BaseType.SEGMENT.value,), segment_type="row")
    assert eligible((paragraph,))
    assert not eligible((row,))
    assert not eligible(())


def test_started_from_a_document_only_workflows_that_take_one_are_offered() -> None:
    assert workflow_eligible((LIMIT,), (), (), None, TYPES, first_step_inputs=(LIMIT,))
    assert not workflow_eligible((LIMIT,), (), (DOCUMENT,), None, TYPES, first_step_inputs=(LIMIT,))


def test_started_from_a_document_its_first_step_must_take_it() -> None:
    """F123: what the first step declares decides, not where the Workflow exposes an input.
    One that embeds examples first and reads the document in a later step doesn't consume
    the document it starts from (Sol S1); one that exposes the document at a later step
    but whose first step reads the bound document does (Sol S2)."""
    assert not workflow_eligible(
        (PASSAGES,), (), (DOCUMENT,), None, TYPES, first_step_inputs=(LIMIT,)
    )
    assert workflow_eligible(
        (PASSAGES,), (), (DOCUMENT,), None, TYPES, first_step_inputs=(PASSAGES, LIMIT)
    )


def test_a_document_in_its_corpus_offers_the_workflows_that_take_the_document() -> None:
    """F123: a Thread started from a document has its corpus at hand too; a Workflow that
    takes only the corpus is not one that consumes the document."""
    corpus = GivenType(types=(BaseType.CORPUS.value,))
    whole_corpus = WorkflowInputDeclaration(
        name="corpus",
        accepts=(TypeRef.of_base(BaseType.CORPUS),),
        required=True,
        label="Corpus",
        description="",
        destination="import.corpus",
    )
    at_hand = (DOCUMENT, corpus)
    assert not workflow_eligible(
        (whole_corpus,),
        (),
        at_hand,
        None,
        TYPES,
        first_step_inputs=(whole_corpus,),
        begins_with=((DOCUMENT,),),
    )
    assert workflow_eligible(
        (PASSAGES, whole_corpus),
        (),
        at_hand,
        None,
        TYPES,
        first_step_inputs=(PASSAGES, whole_corpus),
        begins_with=((DOCUMENT,),),
    )
    # Started from no document, the corpus at hand narrows nothing.
    assert workflow_eligible(
        (LIMIT,), (), (corpus,), None, TYPES, first_step_inputs=(LIMIT,), begins_with=()
    )


def test_an_item_of_a_kind_is_given_by_a_change_set_that_may_hold_it() -> None:
    holds_prompts = TypeRef(
        type=BaseType.CHANGE_SET.value, holds=(item_class(ProjectItemKind.PROMPT),)
    )
    proposal = OutputDeclaration(name="result", produces=(holds_prompts,))
    prompt = TypeRef(type=item_class(ProjectItemKind.PROMPT))
    assert gives((proposal,), prompt, TYPES)
    assert not gives((proposal,), TypeRef(type=item_class(ProjectItemKind.TOOL)), TYPES)


def test_values_come_from_the_most_specific_source_and_reasons_are_codes() -> None:
    inputs = (PASSAGES, LIMIT)
    stepped = readiness(inputs, (DOCUMENT,), {}, {"match.limit": 5}, {}, types=TYPES)
    assert [(item.source, item.value) for item in stepped.inputs] == [
        (ValueSource.CONTEXT, None),
        (ValueSource.STEP_DEFAULT, 5),
    ]
    assert stepped.ready

    run = readiness(
        inputs, (DOCUMENT,), {"limit": 9}, {"match.limit": 5}, {"match.limit": 7}, types=TYPES
    )
    assert [item.source for item in run.inputs] == [ValueSource.CONTEXT, ValueSource.RUN_VALUE]
    assert run.inputs[1].default == 7

    blocked = readiness(inputs, (), {"limit": "many", "other": 1}, {}, {}, types=TYPES)
    assert [(reason.code, reason.input) for reason in blocked.reasons] == [
        (DisabledCode.UNKNOWN_INPUT, "other"),
        (DisabledCode.MISSING_CONTEXT, "subject"),
        (DisabledCode.INVALID_VALUE, "limit"),
    ]
    assert blocked.reasons[1].accepts == PASSAGES.accepts
    assert form_schema(blocked.inputs, TYPES)["required"] == ["subject"]


def test_a_value_fits_its_types() -> None:
    assert value_fits(LIMIT, 3, TYPES)
    assert not value_fits(LIMIT, True, TYPES)  # noqa: FBT003 - a Boolean is not an integer
    text = LIMIT.model_copy(update={"accepts": (TypeRef.of_base(BaseType.STRING),)})
    assert value_fits(text, "A fictional note.", TYPES)
    assert not value_fits(text, 3, TYPES)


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

    def intent(available: tuple[GivenType, ...], workflow: str | None) -> PrepareIntent:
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
async def test_prepare_offers_no_workflow_its_library_withdrew_since_the_pinned_version(
    content_module: ContentModule,
) -> None:
    """PG-6: a start refuses a Workflow withdrawn at its library's current main, the version
    the project pins included, so prepare doesn't offer it (SOT-03b)."""
    library, version, _annotate, flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)
    intent = PrepareIntent(
        version=latest, available=(DOCUMENT,), wanted_output=None, workflow=None, values={}
    )
    (offered,) = (await content_module.process_contracts.prepare(intent)).workflows
    assert str(offered.entry.reference) == flow

    pinned = await content_module.process_items.open_workflow(VersionRef.parse(flow))
    ended = ItemLifecycle(state=LifecycleState.WITHDRAWN, reason="Fictional.")
    withdrawn = pinned.model_copy(update={"lifecycle": ended})
    await merged(content_module, library, [ReplaceItem(VersionRef.parse(flow).item_id, withdrawn)])
    assert (await content_module.process_contracts.prepare(intent)).workflows == ()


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
