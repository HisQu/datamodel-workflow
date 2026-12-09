"""Fictional process items that give the process graph tests each value of a closed list: a
person step of each response kind (W-11), a tool step reading each kind of selector (W-4), an
embedding tool, and a Workflow of each work area (P-20), so the graph writes every term of
those lists."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.definition_values import FloatingItemSelector
from dmw.content.process.selectors import (
    AcceptedInstanceDataSelector,
    CorpusDocumentsSelector,
    DerivedRecordsSelector,
    EarlierResultsSelector,
    FewShotExamplesSelector,
    PinnedExamples,
    ReferenceVocabulariesSelector,
    Selector,
    SourceScopeSelector,
    SourceVersionSelector,
)
from dmw.content.process.step_inputs import PlaceholderSource, SelectorSource
from dmw.content.process.step_responses import (
    ChoiceOption,
    ChoiceResponse,
    DecideResultsResponse,
    KeepMemoryResponse,
    ProposeChangeResponse,
    ReleasePart,
    ReleasePartResponse,
    ReviewChangeSetResponse,
    ReviewMemoryResponse,
    TextResponse,
    WorkspaceFileResponse,
)
from dmw.content.process.steps import HumanStepDefinition, StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import ModelLocation, ModelUse, ToolContent, ToolModel
from dmw.content.process.work_areas import WorkArea
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.definition_files import ProcessContent


def every_work_area(seed: list[ProcessItemVersion]) -> list[ProcessContent]:
    workflow = next(
        version.content for version in seed if isinstance(version.content, WorkflowContent)
    )
    return [workflow.model_copy(update={"theme": area}) for area in WorkArea]


def every_response(seed: list[ProcessItemVersion]) -> list[StepContent]:
    """A seed person step asking for each kind of response but an input review, which the
    seed's review steps ask for (W-11)."""
    person = next(
        version.content
        for version in seed
        if isinstance(version.content, StepContent)
        and isinstance(version.content.definition, HumanStepDefinition)
    )
    responses = (
        TextResponse(kind="text"),
        ChoiceResponse(kind="choice", options=(ChoiceOption(key="keep", label="Keep"),)),
        WorkspaceFileResponse(kind="workspace_file", suffixes=(".pdf",)),
        ReviewChangeSetResponse(kind="review_change_set", input="change_set"),
        DecideResultsResponse(kind="decide_results", input="result"),
        ProposeChangeResponse(kind="propose_change"),
        ReleasePartResponse(kind="release_part", part=ReleasePart.WHAT),
        KeepMemoryResponse(kind="keep_memory"),
        ReviewMemoryResponse(kind="review_memory", input="memory"),
    )
    return [
        person.model_copy(
            update={"definition": person.definition.model_copy(update={"response": response})}
        )
        for response in responses
    ]


def every_selector(tool_step: StepContent) -> StepContent:
    """A seed tool step whose inputs also read each kind of selector the seed's steps do not
    (W-4)."""
    assert isinstance(tool_step.definition, ToolStepDefinition)
    example = FloatingItemSelector(item=str(ItemId.generate()))
    selectors: tuple[Selector, ...] = (
        SourceVersionSelector(kind="source_version", version=1),
        EarlierResultsSelector(kind="earlier_results", version=1),
        AcceptedInstanceDataSelector(kind="accepted_instance_data", version=1),
        ReferenceVocabulariesSelector(kind="reference_vocabularies", version=1),
        CorpusDocumentsSelector(kind="corpus_documents", version=1),
        FewShotExamplesSelector(
            kind="few_shot_examples",
            version=1,
            examples=PinnedExamples(source="items", items=(example,)),
            maximum_examples=1,
            include_notes=False,
        ),
        SourceScopeSelector.for_documents(("fictional-1",)),
        DerivedRecordsSelector(
            kind="derived_records", version=1, record_kind="embedding/1", documents_of="examples"
        ),
    )
    inputs: dict[str, PlaceholderSource] = {
        **tool_step.definition.inputs,
        **{
            selector.kind: SelectorSource(source="selector", selector=selector)
            for selector in selectors
        },
    }
    definition = tool_step.definition.model_copy(update={"inputs": inputs})
    return tool_step.model_copy(update={"definition": definition})


def embedding_tool(seed: list[ProcessItemVersion]) -> ToolContent:
    """A seed tool that embeds text with a fictional local model."""
    tool = next(version.content for version in seed if isinstance(version.content, ToolContent))
    model = ToolModel(
        location=ModelLocation.LOCAL, id="fictional-embedder", revision="0" * 40, dimension=8
    )
    return tool.model_copy(update={"model_use": ModelUse.EMBEDDING, "model": model})
