"""Read-only modelling history whose original input format is no longer executable."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic_core import to_json

from ..content_hash import utf8_sha256
from ..corpus.config import CorpusSearchPolicy
from ..errors import IntegrityViolation
from ..generation.context import CompletionSelection
from ..generation.modelling_inputs import (
    PreparedModellingRun, ResolvedModellingWorkflow, SelectedCQs, SelectedSourceAnnotation,
    require_evidence_scope, require_prepared_identity, require_recorded_workflow_identity,
)
from ..generation.prompts import PromptSource
from ..generation.saved_artifacts import SelectedSavedArtifact
from ..generation.stages.modelling import SourceDocument
from ..projects.context import DatamodelSnapshotRef
from ..text_references import DocumentRef


_ARCHIVED_EXAMPLE_FIELDS = frozenset({
    "examples", "example_task", "example_requested_count", "example_selection_reason",
    "example_selection_warnings",
})


class RecordedModellingInputs(BaseModel):
    """Only the typed facts used by the audit; unrelated recorded fields stay raw."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    project_id: str
    branch: str
    sources: tuple[SourceDocument, ...] = Field(min_length=1)
    reference_materials: tuple[SourceDocument, ...] = ()
    corpus_search_policy: CorpusSearchPolicy | None = None
    snapshot: DatamodelSnapshotRef
    selection: CompletionSelection
    selected_cqs: SelectedCQs | None = None
    selected_annotations: tuple[SelectedSourceAnnotation, ...] = ()
    selected_artifacts: tuple[SelectedSavedArtifact, ...] = ()


@dataclass(frozen=True)
class HistoricalModellingRun:
    """An original byte identity and a separate typed, non-executable audit view."""

    inputs: RecordedModellingInputs
    original_input_json: str
    input_sha256: str
    prompt_source: PromptSource
    prompt_yaml: str
    prompt_sha256: str
    resolved_workflow: ResolvedModellingWorkflow | None
    resolved_workflow_sha256: str | None
    evidence_documents: tuple[DocumentRef, ...]
    kind: Literal["datamodel"] = "datamodel"


def _example_evidence(recorded: dict[str, Any]) -> tuple[DocumentRef, ...]:
    examples = list(recorded.get("examples", ()))
    examples.extend(example for group in recorded.get("example_groups", ())
                    for example in group["examples"])
    return tuple(DocumentRef.model_validate(reference) for example in examples
                 for reference in (example["document"], *example.get("evidence_documents", ())))


def audit_modelling_run(recorded: dict[str, Any]) -> PreparedModellingRun | HistoricalModellingRun:
    """Verify original bytes before decoding an archived projection; never rewrite them."""
    raw_inputs = recorded["inputs"]
    if not _ARCHIVED_EXAMPLE_FIELDS.intersection(raw_inputs):
        prepared = PreparedModellingRun.model_validate_json(to_json(recorded))
        require_prepared_identity(prepared)
        return prepared
    original_json = to_json(raw_inputs).decode("utf-8")
    if (utf8_sha256(original_json) != recorded["input_sha256"]
            or utf8_sha256(recorded["prompt_yaml"]) != recorded["prompt_sha256"]):
        raise IntegrityViolation("historical modelling bytes differ from their original identity")
    inputs = RecordedModellingInputs.model_validate_json(to_json(raw_inputs))
    references = tuple(dict.fromkeys((
        *(source.document for source in (*inputs.sources, *inputs.reference_materials)),
        *_example_evidence(raw_inputs),
        *(inputs.selected_cqs.evidence_documents if inputs.selected_cqs is not None else ()),
        *(reference for artifact in inputs.selected_artifacts for reference in artifact.evidence_documents),
        *(DocumentRef.model_validate(reference)
          for reference in (raw_inputs.get("prior_proposal") or {}).get("evidence_documents", ())),
    )))
    require_evidence_scope(references, project_id=inputs.project_id,
                           corpus_id=inputs.sources[0].document.corpus_id, label="saved modelling")
    raw_workflow = recorded.get("resolved_workflow")
    historical = HistoricalModellingRun(
        inputs=inputs, original_input_json=original_json, input_sha256=recorded["input_sha256"],
        prompt_source=PromptSource.model_validate_json(to_json(recorded["prompt_source"])),
        prompt_yaml=recorded["prompt_yaml"], prompt_sha256=recorded["prompt_sha256"],
        resolved_workflow=(ResolvedModellingWorkflow.model_validate_json(to_json(raw_workflow))
                           if raw_workflow is not None else None),
        resolved_workflow_sha256=recorded.get("resolved_workflow_sha256"),
        evidence_documents=references,
    )
    require_recorded_workflow_identity(historical)
    return historical
