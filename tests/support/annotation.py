"""Exact preparation, validation, and bounded provider feedback."""

from __future__ import annotations

from gta.completion import (
    CompletionResponse,
    Message,
    Usage,
)

from datamodel_workflow.generation.context import (
    AnnotationInput,
    CompletionSelection,
    PreparedRun,
    SourceSection,
)
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.generation.engine import prepare_annotation
from datamodel_workflow.generation.prompts import bundled_annotation_prompt
from datamodel_workflow.projects.context import DatamodelSnapshotRef
from datamodel_workflow.text_references import document_reference


def annotation_inputs(
    *, feedback_limit: int = 1, intent: str = "Identify names"
) -> AnnotationInput:
    header = "😀 Abardus"
    subentry = "Roma"
    text = f"{header}\n{subentry}"
    return AnnotationInput(
        document=document_reference(
            project_id="rg", corpus_id="rg", document_id="one", revision="2", text=text
        ),
        document_text=text,
        intent=intent,
        header=SourceSection(text=header, start=0, end=len(header)),
        subentries=(
            SourceSection(text=subentry, start=len(header) + 1, end=len(text)),
        ),
        snapshot=DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
        selection=CompletionSelection(provider="test", model="test"),
        configuration_sha256="c" * 64,
        guidelines="### Kategorie: Names\n#### Label: Person\n#### Label: Place",
        feedback_limit=feedback_limit,
        estimated_output_tokens=4096,
    )


SOURCE = PromptSource(
    repository="HisQu/Prompts",
    commit_sha="d" * 40,
    path="prompts/rg_annotation_v1.yaml",
    scope="default",
)
VALID = (
    'Header:\nEntities: [Person: "Abardus"]\n\nSubentries:\n'
    'Subentry 1:\nEntities: [Place: "Roma"]'
)


def prepared_annotation(*, feedback_limit: int = 1) -> PreparedRun:
    return prepare_annotation(
        annotation_inputs(feedback_limit=feedback_limit),
        prompt_yaml=bundled_annotation_prompt(),
        source=SOURCE,
    )


def response(text: str) -> CompletionResponse:
    return CompletionResponse(
        message=Message(role="assistant", content=text),
        usage=Usage(input_tokens=12, output_tokens=9),
    )


