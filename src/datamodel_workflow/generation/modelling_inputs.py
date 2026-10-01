"""Frozen and checked inputs for a modelling attempt."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation

import json
from collections.abc import Iterable
from typing import Literal, Protocol, Self

from pydantic import Field, TypeAdapter, model_validator

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from ..corpus.config import CorpusSearchPolicy
from ..datamodel_snapshots.models import SnapshotManifest
from ..knowledge.config import KnowledgeConfig
from datamodel_workflow.core.context import DatamodelSnapshotRef
from ..rdf import verify_file
from datamodel_workflow.core.text_references import (
    DocumentRef,
    TextSha256,
    require_document_text,
)
from datamodel_workflow.validation.models import RdfInput, ValidationInput
from ..validation.identity import report_identity
from .checking import DraftEditScope, EvidenceRequirements
from datamodel_workflow.generation.context import (
    AnnotationDraft,
    CompletionSelection,
    SourceSection,
    WorkflowContextChoice,
)
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.reports import StageReport
from .examples import EXAMPLE_TASKS, AcceptedExampleGroup, ExampleTask
from .limits import (
    DEFAULT_RUN_LIMITS,
    MAX_ACCEPTED_EXAMPLES,
    ModellingEstimatedTokens,
    OutputChoice,
    PositiveTokenCount,
    RunLimits,
    WorkflowFeedbackLimit,
)
from .prompts import PromptSource, PromptStage, ResolvedPromptSet, placeholders
from .saved_artifacts import SelectedSavedArtifact
from .stages.artifacts import ABoxProposal, SHACLProposal, TBoxProposal
from .stages.assessments import AssessedArtifact
from datamodel_workflow.generation.stages.modelling import (
    CQProposal,
    ModelProposal,
    PlanProposal,
)
from datamodel_workflow.core.source import SourceDocument
from .verification import VerificationArtifact

MAX_MODELLING_INSTRUCTION_CHARACTERS = 16_000
MAX_MODELLING_SOURCE_CHARACTERS = 500_000
_MODELLING_FEEDBACK = TypeAdapter(WorkflowFeedbackLimit)
_MODELLING_ESTIMATED_TOKENS = TypeAdapter(ModellingEstimatedTokens)
_MODELLING_REQUEST_BUDGET = TypeAdapter(PositiveTokenCount)

ArtifactProposal = (
    PlanProposal
    | TBoxProposal
    | ABoxProposal
    | SHACLProposal
    | VerificationArtifact
    | AssessedArtifact
)
StageProposal = CQProposal | ModelProposal | ArtifactProposal


class ModellingEvidenceInputs(Protocol):
    @property
    def scope(self) -> ModellingScope: ...
    @property
    def evidence(self) -> ModellingEvidence: ...


def require_evidence_scope(
    references: Iterable[DocumentRef],
    *,
    project_id: str,
    corpus_id: str,
    label: str,
) -> None:
    """Check one shared scope invariant; current access remains the caller's authority."""
    if any(
        (reference.project_id, reference.corpus_id) != (project_id, corpus_id)
        for reference in references
    ):
        raise ValueError(f"{label} evidence is outside the prepared corpus")


class AnnotationSourceInput(FrozenModel):
    """Server-selected sections and labels for one exact source revision."""

    source_id: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,120}$")
    header: SourceSection
    subentries: tuple[SourceSection, ...] = ()
    allowed_labels: tuple[str, ...] = Field(min_length=1)
    category_names: tuple[str, ...] = ()

    @model_validator(mode="after")
    def labels(self) -> Self:
        if len(set(self.allowed_labels)) != len(self.allowed_labels) or any(
            not item.strip() or len(item) > 120 for item in self.allowed_labels
        ):
            raise ValueError("annotation labels must be unique, bounded and nonempty")
        return self


class PriorModellingProposal(FrozenModel):
    """Explicit reviewed draft reference and selected proposed interpretation."""

    artifact_ref: str = Field(min_length=1, max_length=500)
    cqs: CQProposal | None = Field(default=None, exclude_if=lambda value: value is None)
    plan: PlanProposal | None = None
    model: ModelProposal | None = None
    artifact_kind: (
        Literal["plan", "tbox", "abox", "shacl", "verification", "assessment"] | None
    ) = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    artifact: ArtifactProposal | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )

    @property
    def question_proposal(self) -> CQProposal | PlanProposal | None:
        """Read questions from the original model/CQ or independent plan payload."""
        if self.cqs is not None:
            return self.cqs
        if self.plan is not None:
            return self.plan
        return self.artifact if isinstance(self.artifact, PlanProposal) else None

    @model_validator(mode="after")
    def exact_artifact_type(self) -> Self:
        if len(set(self.evidence_documents)) != len(self.evidence_documents):
            raise ValueError("prior modelling evidence documents must be distinct")
        kinds = {
            "plan": PlanProposal,
            "tbox": TBoxProposal,
            "abox": ABoxProposal,
            "shacl": SHACLProposal,
            "verification": VerificationArtifact,
            "assessment": AssessedArtifact,
        }
        if (self.artifact_kind is None) != (self.artifact is None):
            raise ValueError(
                "prior artifact kind and proposal must be supplied together"
            )
        if self.artifact_kind is not None and not isinstance(
            self.artifact, kinds[self.artifact_kind]
        ):
            raise ValueError("prior artifact differs from its selected kind")
        return self


class SelectedCQs(FrozenModel):
    """One saved decision's exact, unassessed questions selected for a new attempt."""

    thread_id: str = Field(min_length=1, max_length=120)
    decision_item_id: str = Field(min_length=1, max_length=120)
    result_sha256: TextSha256
    proposal: CQProposal
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )

    @model_validator(mode="after")
    def exact_result(self) -> Self:
        if json_sha256(self.proposal.model_dump(mode="json")) != self.result_sha256:
            raise ValueError("selected CQ result differs from its saved decision hash")
        if len(set(self.evidence_documents)) != len(self.evidence_documents):
            raise ValueError("selected CQ evidence documents must be distinct")
        return self


class SelectedSourceAnnotation(FrozenModel):
    """One published accepted annotation of an exact modelling source."""

    source_id: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,120}$")
    document: DocumentRef
    snapshot_sha256: TextSha256
    accepted_revision: int = Field(strict=True, ge=1)
    content_sha256: TextSha256
    draft: AnnotationDraft
    report: StageReport
    section_spans: tuple[tuple[int, int], ...]

    @model_validator(mode="after")
    def exact_content(self) -> Self:
        if not self.report.valid or self.report.issues:
            raise ValueError("selected source annotation needs a valid accepted report")
        if (
            json_sha256(
                {
                    "draft": self.draft.model_dump(mode="json"),
                    "report": self.report.model_dump(mode="json"),
                    "section_spans": [list(span) for span in self.section_spans],
                }
            )
            != self.content_sha256
        ):
            raise ValueError(
                "selected source annotation differs from accepted content hash"
            )
        return self


class ModellingScope(FrozenModel):
    """Authorized project, branch, snapshot and configuration identity."""

    project_id: str = Field(min_length=1)
    branch: str = Field(min_length=1)
    snapshot: DatamodelSnapshotRef
    configuration_sha256: TextSha256


class ModellingEvidence(FrozenModel):
    """Exact primary and reference sources with their source-specific preparation."""

    sources: tuple[SourceDocument, ...] = Field(min_length=1, max_length=20)
    reference_materials: tuple[SourceDocument, ...] = Field(
        default=(),
        max_length=20,
        exclude_if=lambda value: not value,
    )
    corpus_search_policy: CorpusSearchPolicy | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    annotation_sources: tuple[AnnotationSourceInput, ...] = ()


class ModellingReuse(FrozenModel):
    """Exact selected questions, accepted annotations, saved artifacts and examples."""

    example_groups: tuple[AcceptedExampleGroup, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    selected_cqs: SelectedCQs | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    selected_annotations: tuple[SelectedSourceAnnotation, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )
    selected_artifacts: tuple[SelectedSavedArtifact, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )


class ModellingContext(FrozenModel):
    """Frozen knowledge bytes, index identity and authored context choices."""

    knowledge_config: KnowledgeConfig | None = None
    context_choice: WorkflowContextChoice | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    guidelines: str = ""
    context_text: str = Field(min_length=1)
    index_identity_sha256: TextSha256


class ModellingInstruction(FrozenModel):
    """Current intent, explicit correction and selected evidence requirements."""

    intent: str = Field(min_length=1, max_length=MAX_MODELLING_INSTRUCTION_CHARACTERS)
    correction: str | None = Field(
        default=None, max_length=MAX_MODELLING_INSTRUCTION_CHARACTERS
    )
    prior_proposal: PriorModellingProposal | None = None
    evidence: EvidenceRequirements = EvidenceRequirements()


class ModellingTarget(FrozenModel):
    """Verified base artifacts and the permitted draft edit scope."""

    base: ValidationInput
    target_module_id: str = Field(min_length=1)
    shape_modules: tuple[RdfInput, ...] = ()
    edit: DraftEditScope

    @model_validator(mode="after")
    def owned_scope(self) -> Self:
        if not self.edit.owned_namespaces:
            raise ValueError("modelling needs an owned namespace")
        return self


class ModellingExecution(FrozenModel):
    """Frozen connection selection and the shared engine limits under modelling policy."""

    selection: CompletionSelection
    temperature: float | None = None
    tool_mode: Literal["native", "emulated"] = "native"
    limits: RunLimits = DEFAULT_RUN_LIMITS

    @model_validator(mode="after")
    def modelling_limits(self) -> Self:
        _MODELLING_FEEDBACK.validate_python(self.limits.feedback_limit)
        _MODELLING_ESTIMATED_TOKENS.validate_python(
            self.limits.max_total_estimated_tokens
        )
        _MODELLING_REQUEST_BUDGET.validate_python(self.limits.request_token_budget)
        if self.limits.max_provider_calls_per_stage < 2:
            raise ValueError("modelling requires at least two provider calls per stage")
        return self


class ModellingInput(FrozenModel):
    scope: ModellingScope
    evidence: ModellingEvidence
    reuse: ModellingReuse = ModellingReuse()
    context: ModellingContext
    instruction: ModellingInstruction
    target: ModellingTarget
    execution: ModellingExecution

    @model_validator(mode="after")
    def scoped_inputs(self) -> Self:
        _validate_sources(self)
        _validate_selected_evidence(self)
        _validate_example_groups(self)
        _validate_example_records(self)
        _validate_annotation_sections(self)
        manifest = _validate_base(self)
        _validate_shape_inputs(self, manifest)
        _validate_target_paths(self, manifest)
        return self


def _validate_sources(inputs: ModellingInput) -> None:
    if not inputs.instruction.intent.strip() or not inputs.scope.branch.strip():
        raise ValueError("modelling needs explicit intent and branch")
    cited_sources = (*inputs.evidence.sources, *inputs.evidence.reference_materials)
    if len({item.source_id for item in cited_sources}) != len(cited_sources):
        raise ValueError("prepared source IDs must be unique")
    if any(
        item.document.project_id != inputs.scope.project_id for item in cited_sources
    ):
        raise ValueError("all selected sources must belong to the authorized project")
    if len({item.document for item in cited_sources}) != len(cited_sources):
        raise ValueError("the same source revision cannot be selected twice")
    if any(
        item.document.corpus_id != inputs.evidence.sources[0].document.corpus_id
        for item in cited_sources
    ):
        raise ValueError("reference materials must belong to the selected corpus")
    if sum(len(item.text) for item in cited_sources) > MAX_MODELLING_SOURCE_CHARACTERS:
        raise ValueError(
            f"selected source text exceeds {MAX_MODELLING_SOURCE_CHARACTERS} characters"
        )


def _validate_selected_evidence(inputs: ModellingInput) -> None:
    if inputs.reuse.selected_cqs is not None:
        require_evidence_scope(
            inputs.reuse.selected_cqs.evidence_documents,
            project_id=inputs.scope.project_id,
            corpus_id=inputs.evidence.sources[0].document.corpus_id,
            label="selected CQ",
        )
    if inputs.reuse.selected_annotations and (
        len(inputs.reuse.selected_annotations) != len(inputs.evidence.sources)
        or any(
            (annotation.source_id, annotation.document, annotation.snapshot_sha256)
            != (source.source_id, source.document, inputs.scope.snapshot.closure_sha256)
            for annotation, source in zip(
                inputs.reuse.selected_annotations, inputs.evidence.sources, strict=True
            )
        )
    ):
        raise ValueError("selected annotations must match every exact primary source")
    if len({item.alias for item in inputs.reuse.selected_artifacts}) != len(
        inputs.reuse.selected_artifacts
    ):
        raise ValueError("selected saved artifact aliases must be distinct")
    require_evidence_scope(
        (
            reference
            for item in inputs.reuse.selected_artifacts
            for reference in item.evidence_documents
        ),
        project_id=inputs.scope.project_id,
        corpus_id=inputs.evidence.sources[0].document.corpus_id,
        label="selected saved artifact",
    )
    if inputs.instruction.prior_proposal is not None:
        require_evidence_scope(
            inputs.instruction.prior_proposal.evidence_documents,
            project_id=inputs.scope.project_id,
            corpus_id=inputs.evidence.sources[0].document.corpus_id,
            label="prior modelling",
        )


def _validate_example_groups(inputs: ModellingInput) -> None:
    if len({group.task for group in inputs.reuse.example_groups}) != len(
        inputs.reuse.example_groups
    ):
        raise ValueError("each accepted example task needs one group")
    if (
        sum(len(group.examples) for group in inputs.reuse.example_groups)
        > MAX_ACCEPTED_EXAMPLES
        or sum(group.requested_count or 0 for group in inputs.reuse.example_groups)
        > MAX_ACCEPTED_EXAMPLES
    ):
        raise ValueError("accepted example groups exceed the run limit")


def _validate_example_records(inputs: ModellingInput) -> None:
    for example in (
        example for group in inputs.reuse.example_groups for example in group.examples
    ):
        require_evidence_scope(
            example.evidence_documents,
            project_id=inputs.scope.project_id,
            corpus_id=inputs.evidence.sources[0].document.corpus_id,
            label="accepted example",
        )
        if (
            example.document.project_id != inputs.scope.project_id
            or example.snapshot_sha256 != inputs.scope.snapshot.closure_sha256
        ):
            raise ValueError("accepted example is outside prepared project or snapshot")
        require_document_text(example.document, example.source_text)
        try:
            json.dumps(example.accepted_output, ensure_ascii=False)
        except (TypeError, ValueError) as error:
            raise ValueError(
                "accepted example output must be JSON serializable"
            ) from error


def _validate_annotation_sections(inputs: ModellingInput) -> None:
    if inputs.evidence.annotation_sources:
        if {item.source_id for item in inputs.evidence.annotation_sources} != {
            item.source_id for item in inputs.evidence.sources
        } or len(inputs.evidence.annotation_sources) != len(inputs.evidence.sources):
            raise ValueError(
                "annotation sections must match every selected source exactly"
            )
        for item in inputs.evidence.annotation_sources:
            source = next(
                source
                for source in inputs.evidence.sources
                if source.source_id == item.source_id
            )
            if (
                "\n".join(section.text for section in (item.header, *item.subentries))
                != source.text
            ):
                raise ValueError("annotation sections must recompose exact source text")
            offset = 0
            for section in (item.header, *item.subentries):
                if (
                    section.start != offset
                    or source.text[section.start : section.end] != section.text
                ):
                    raise ValueError(
                        "annotation section offsets differ from exact source"
                    )
                offset = section.end + 1


def _validate_base(inputs: ModellingInput) -> SnapshotManifest:
    if (
        inputs.instruction.correction is not None
        and not inputs.instruction.correction.strip()
    ):
        raise ValueError("correction must contain text")
    if inputs.target.base.closure_sha256 != inputs.scope.snapshot.closure_sha256:
        raise ValueError("base artifacts differ from the selected snapshot")
    if inputs.target.base.policy.require_reviewed:
        raise ValueError("Mode A uses a draft checking policy, never release approval")
    report_identity(inputs.target.base)
    if inputs.target.base.manifest_json is None:
        raise ValueError("modelling preparation requires the verified base manifest")
    manifest = SnapshotManifest.model_validate_json(inputs.target.base.manifest_json)
    if not any(
        module.module_id == inputs.target.target_module_id
        and module.tbox.path == inputs.target.edit.target_module_path
        for module in manifest.modules
    ):
        raise ValueError("writable module ID/path differs from the selected closure")
    if any(not value.strip() for value in inputs.target.edit.owned_namespaces):
        raise ValueError("owned namespaces cannot be empty")
    return manifest


def _validate_shape_inputs(inputs: ModellingInput, manifest: SnapshotManifest) -> None:
    for shape_input in inputs.target.shape_modules:
        verify_file(shape_input)
    expected_shapes = {
        (artifact.source.path, artifact.source.sha256)
        for module in manifest.modules
        for artifact in module.artifacts
        if artifact.role == "shapes"
    }
    actual_shapes = {(item.path, item.sha256) for item in inputs.target.shape_modules}
    if actual_shapes != expected_shapes or len(actual_shapes) != len(
        inputs.target.shape_modules
    ):
        raise ValueError("shape inputs must match every pinned shape artifact exactly")
    if (
        inputs.target.base.shapes is not None
        and inputs.target.base.shapes not in inputs.target.shape_modules
    ):
        raise ValueError("candidate must retain the pinned base shapes")


def _validate_target_paths(inputs: ModellingInput, manifest: SnapshotManifest) -> None:
    protected_paths = {item.path for item in inputs.target.base.modules} | {
        item.path for item in inputs.target.base.cq_catalogues.values()
    }
    if inputs.target.edit.target_shapes_path in protected_paths:
        raise ValueError("shape target must not replace an ontology or CQ catalogue")
    target = next(
        module
        for module in manifest.modules
        if module.module_id == inputs.target.target_module_id
    )
    pinned_cqs = [
        artifact.source.path for artifact in target.artifacts if artifact.role == "cqs"
    ]
    pinned_path = pinned_cqs[0] if len(pinned_cqs) == 1 else None
    if len(pinned_cqs) > 1:
        raise ValueError("target module has multiple CQ catalogue sources")
    cq_path = inputs.target.edit.target_cqs_path or pinned_path
    if cq_path is None:
        raise ValueError("new target CQ catalogue needs an explicit owned path")
    if pinned_path is not None:
        if (
            cq_path != pinned_path
            or inputs.target.target_module_id not in inputs.target.base.cq_catalogues
        ):
            raise ValueError("target CQ path differs from pinned catalogue")
    elif (
        cq_path.startswith("@")
        or cq_path in protected_paths
        or cq_path in {item.path for item in inputs.target.shape_modules}
    ):
        raise ValueError("new target CQ path conflicts with pinned sources")
    if cq_path == inputs.target.edit.target_shapes_path:
        raise ValueError("target CQ and shape paths must differ")


def evidence_sources(
    inputs: ModellingEvidenceInputs,
    discovered: tuple[SourceDocument, ...] = (),
) -> tuple[SourceDocument, ...]:
    """Offer exact primary and reference text to citation checks, never target selection."""
    from .search import merge_evidence_sources

    return merge_evidence_sources(
        (*inputs.evidence.sources, *inputs.evidence.reference_materials), discovered
    )


class ResolvedAnnotationFormat(FrozenModel):
    """Exact formatting bytes; source text stays in the frozen annotation sections."""

    subentry_prefixes: tuple[str, ...]
    subentry_suffix: str
    subentry_separator: str
    empty_subentries: str


class ResolvedStageInputs(FrozenModel):
    """Stage/source-specific marker values frozen before provider dispatch."""

    stage_id: str
    source_id: str | None
    values: dict[str, str]
    annotation_format: ResolvedAnnotationFormat | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class ResolvedPromptInputs(FrozenModel):
    """Shared prompt data stored once, with exact formatted examples and unit values."""

    common_values: dict[str, str]
    example_groups: dict[ExampleTask, tuple[str, ...]]
    example_fallbacks: dict[str, str]
    units: tuple[ResolvedStageInputs, ...]


class ResolvedModellingWorkflow(FrozenModel):
    """Preparation-time execution facts, independent of later installed resolvers."""

    schema_version: Literal[1] = 1
    prompt_sha256: TextSha256
    prompt_source_sha256: TextSha256
    input_sha256: TextSha256
    prompt_set: ResolvedPromptSet
    execution_units: tuple[tuple[str, str | None], ...] = Field(min_length=1)
    proposal_kinds: dict[str, str]
    rendered_inputs: ResolvedPromptInputs

    @property
    def stages(self) -> tuple[PromptStage, ...]:
        return self.prompt_set.stages

    @model_validator(mode="after")
    def exact_stage_identities(self) -> Self:
        stage_ids = tuple(stage.id for stage in self.stages)
        if len(set(stage_ids)) != len(stage_ids) or set(self.proposal_kinds) != set(
            stage_ids
        ):
            raise ValueError(
                "resolved workflow needs distinct stages and one proposal kind per stage"
            )
        if (
            tuple(dict.fromkeys(stage_id for stage_id, _ in self.execution_units))
            != stage_ids
        ):
            raise ValueError(
                "resolved execution units differ from the recorded stage order"
            )
        _validate_frozen_prompt_inputs(self)
        return self


def _validate_frozen_unit_markers(
    stage: PromptStage,
    frozen: ResolvedPromptInputs,
    unit: ResolvedStageInputs,
) -> None:
    expected = (
        {"allowed_labels", "category_names"}
        if stage.parser == "annotation"
        else set()
        if stage.parser == "verify_abox"
        else {"proposal_schema"}
    )
    if set(unit.values) != expected:
        raise ValueError("frozen stage input values differ from the execution mode")
    if (unit.annotation_format is not None) != (stage.parser == "annotation"):
        raise ValueError("frozen annotation formatting differs from the execution mode")
    markers = (
        marker
        for message in stage.messages
        for marker in placeholders(message.template)
    )
    for source, count in markers:
        if source.startswith("input."):
            if source[6:] not in stage.inputs or count is not None:
                raise ValueError("frozen prompt has an unbound artifact marker")
        elif source == "examples" or source.startswith("examples."):
            task = "annotation" if source == "examples" else source[9:]
            if task not in frozen.example_groups:
                raise ValueError("frozen prompt has no recorded example group")
            if source not in frozen.example_fallbacks:
                raise ValueError("frozen prompt has no recorded empty-example text")
        elif (
            source not in frozen.common_values
            and source not in unit.values
            and not (
                stage.parser == "annotation"
                and source in {"document.header", "document.subentries"}
            )
        ):
            raise ValueError("frozen prompt has an unresolved static marker")


def _validate_frozen_prompt_inputs(workflow: ResolvedModellingWorkflow) -> None:
    frozen = workflow.rendered_inputs
    expected = {
        "intent",
        "sources",
        "guidelines",
        "datamodel.relevant",
        "workflow_context",
    }
    expected.update(f"material.{alias}" for alias in workflow.prompt_set.materials)
    if set(frozen.common_values) != expected or not set(frozen.example_groups) <= set(
        EXAMPLE_TASKS
    ):
        raise ValueError(
            "frozen prompt inputs have unsupported common values or example groups"
        )
    if not set(frozen.example_fallbacks) <= {
        "examples",
        *(f"examples.{task}" for task in EXAMPLE_TASKS),
    }:
        raise ValueError("frozen prompt inputs have unsupported empty-example markers")
    if (
        tuple((unit.stage_id, unit.source_id) for unit in frozen.units)
        != workflow.execution_units
    ):
        raise ValueError("frozen input units differ from the recorded execution units")
    stages = {stage.id: stage for stage in workflow.stages}
    for unit in frozen.units:
        _validate_frozen_unit_markers(stages[unit.stage_id], frozen, unit)


class ModellingEvidenceRun(Protocol):
    @property
    def input_sha256(self) -> str: ...
    @property
    def inputs(self) -> ModellingEvidenceInputs: ...
    @property
    def prompt_sha256(self) -> str: ...
    @property
    def prompt_source(self) -> PromptSource: ...
    @property
    def resolved_workflow(self) -> ResolvedModellingWorkflow: ...
    @property
    def resolved_workflow_sha256(self) -> str: ...


class PreparedModellingRun(FrozenModel):
    kind: Literal["datamodel"] = "datamodel"
    inputs: ModellingInput
    input_sha256: TextSha256
    prompt_source: PromptSource
    prompt_yaml: str
    prompt_sha256: TextSha256
    resolved_workflow: ResolvedModellingWorkflow
    resolved_workflow_sha256: TextSha256

    @model_validator(mode="after")
    def recorded_output_reservation(self) -> Self:
        OutputChoice(
            max_output_tokens=self.inputs.execution.limits.max_output_tokens,
            estimated_output_tokens=self.inputs.execution.limits.estimated_output_tokens,
        )
        return self


def require_prepared_identity(prepared: PreparedModellingRun) -> None:
    """Verify that declared hashes still identify the exact frozen inputs and prompt."""
    if (
        utf8_sha256(prepared.inputs.model_dump_json()) != prepared.input_sha256
        or utf8_sha256(prepared.prompt_yaml) != prepared.prompt_sha256
    ):
        raise IntegrityViolation("prepared modelling inputs changed after preparation")
    require_recorded_workflow_identity(prepared)


def require_recorded_workflow_identity(prepared: ModellingEvidenceRun) -> None:
    """Verify recorded graph identity without resolving the current recipe."""
    workflow = prepared.resolved_workflow
    units = tuple(
        (stage.id, source.source_id if stage.parser == "annotation" else None)
        for stage in workflow.stages
        for source in (
            prepared.inputs.evidence.sources
            if stage.parser == "annotation"
            else prepared.inputs.evidence.sources[:1]
        )
    )
    if (
        json_sha256(workflow.model_dump(mode="json"))
        != prepared.resolved_workflow_sha256
        or workflow.prompt_sha256 != prepared.prompt_sha256
        or workflow.prompt_source_sha256
        != json_sha256(prepared.prompt_source.model_dump(mode="json"))
        or workflow.input_sha256 != prepared.input_sha256
        or workflow.execution_units != units
    ):
        raise IntegrityViolation("resolved workflow differs from the frozen attempt")


def prepared_workflow(prepared: PreparedModellingRun) -> ResolvedModellingWorkflow:
    """Require recorded execution facts before processing an existing attempt."""
    require_prepared_identity(prepared)
    return prepared.resolved_workflow


def prepared_prompt_set(prepared: PreparedModellingRun) -> ResolvedPromptSet:
    return prepared_workflow(prepared).prompt_set
