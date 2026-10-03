"""One immutable model contract for any extraction recipe."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Annotated, Literal
from pydantic import Field, model_validator

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.limits import (
    RunLimits,
    OutputChoice,
    resolve_output_choice,
)
from datamodel_workflow.corpus.mapping import MappingRecipe
from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements
from datamodel_workflow.knowledge.config import KnowledgeConfig
from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from datamodel_workflow.datamodel.snapshots.models import PinnedSource, git_blob_sha
from datamodel_workflow.datamodel.validation.catalogue import pinned_cq_catalogue_issue
from datamodel_workflow.datamodel.validation.identity import (
    digest,
    recorded_report_identity,
    tool_versions,
)
from datamodel_workflow.datamodel.validation.models import ValidationInput


class ExtractionExecutionPolicy(FrozenModel):
    """Reviewed generation and context policy, independent of each source's text."""

    evidence: EvidenceRequirements
    guidelines: GuidelinesContext
    limits: RunLimits
    knowledge_config: KnowledgeConfig | None = None
    corpus_search_policy: CorpusSearchPolicy | None = None
    knowledge_mode: Literal["full", "ranked"] = "full"
    tool_context_budget: int | None = Field(default=None, strict=True, ge=1)
    temperature: float | None = Field(default=None, allow_inf_nan=False)
    mapping_recipe: MappingRecipe | None = None
    mapping_recipe_source: PinnedSource | None = None

    @model_validator(mode="after")
    def exact_mapping(self) -> ExtractionExecutionPolicy:
        if (self.mapping_recipe is None) != (self.mapping_recipe_source is None):
            raise ValueError(
                "Frozen mapping requires its exact source and parsed recipe"
            )
        if (
            self.mapping_recipe_source is not None
            and MappingRecipe.model_validate_json(self.mapping_recipe_source.content)
            != self.mapping_recipe
        ):
            raise ValueError("Frozen mapping differs from its pinned source")
        return self


def require_mapping_recipe(policy: ExtractionExecutionPolicy) -> MappingRecipe:
    """A released mapping may only use the recipe included in its authority."""
    if policy.mapping_recipe is None:
        raise InvalidRequest(
            "The reviewed release has no frozen mapping recipe",
            code="pipeline.release_mapping",
        )
    return policy.mapping_recipe


def require_generation_choices(
    policy: ExtractionExecutionPolicy,
    output_choice: OutputChoice | None,
    temperature: float | None,
) -> tuple[RunLimits, float | None]:
    limits = policy.limits
    output = resolve_output_choice(
        output_choice,
        max_output_tokens=limits.max_output_tokens,
        estimated_output_tokens=limits.estimated_output_tokens,
    )
    expected = resolve_output_choice(
        None,
        max_output_tokens=limits.max_output_tokens,
        estimated_output_tokens=limits.estimated_output_tokens,
    )
    if output != expected or (
        temperature is not None and temperature != policy.temperature
    ):
        raise InvalidRequest(
            "Generation choices differ from the reviewed release policy",
            code="pipeline.release_policy",
        )
    return limits, policy.temperature


@dataclass(frozen=True)
class ExtractionCandidate:
    contract: ValidationInput
    contract_sha256: str
    candidate_sha256: str
    tool_versions: dict[str, str]
    model_origin: ArtifactRef | None = None
    recipe_source: PinnedSource | None = None
    recipe_sha256: str | None = None
    execution_policy: Annotated[
        ExtractionExecutionPolicy | None, Field(exclude_if=lambda value: value is None)
    ] = None


ExtractionContract = ExtractionCandidate


def candidate_identity(candidate: ExtractionCandidate) -> str:
    return json_sha256(
        {
            "contract_sha256": candidate.contract_sha256,
            "tool_versions": candidate.tool_versions,
            "model_origin": candidate.model_origin.model_dump(mode="json")
            if candidate.model_origin
            else None,
            "recipe_source": candidate.recipe_source.model_dump(mode="json")
            if candidate.recipe_source
            else None,
            "recipe_sha256": candidate.recipe_sha256,
            **(
                {"execution_policy": candidate.execution_policy.model_dump(mode="json")}
                if candidate.execution_policy is not None
                else {}
            ),
        }
    )


def prepare_candidate(
    contract: ValidationInput,
    *,
    model_origin: ArtifactRef | None = None,
    recipe_source: PinnedSource | None = None,
    execution_policy: ExtractionExecutionPolicy | None = None,
) -> ExtractionCandidate:
    frozen = deepcopy(contract)
    _validate_contract(frozen)
    versions = tool_versions()
    candidate = ExtractionCandidate(
        frozen,
        _recorded_contract_identity(frozen, versions),
        "0" * 64,
        versions,
        model_origin,
        recipe_source,
        digest(recipe_source.content) if recipe_source else None,
        execution_policy,
    )
    from dataclasses import replace

    candidate = replace(candidate, candidate_sha256=candidate_identity(candidate))
    verify_candidate(candidate)
    return candidate


def verify_recorded_candidate(candidate: ExtractionCandidate) -> None:
    versions = candidate.tool_versions
    if set(versions) != {"checker", "rdflib", "pyshacl"} or any(
        not isinstance(value, str) or not value.strip() for value in versions.values()
    ):
        raise IntegrityViolation("Recorded candidate tool versions are incomplete")
    if (
        _recorded_contract_identity(candidate.contract, versions)
        != candidate.contract_sha256
    ):
        raise IntegrityViolation("Recorded model contract identity is invalid")
    source = candidate.recipe_source
    if source is None:
        if candidate.recipe_sha256 is not None:
            raise IntegrityViolation("Recipe hash has no recorded source")
    elif digest(source.content) != candidate.recipe_sha256 or (
        source.expected_blob_sha is not None
        and git_blob_sha(source.content) != source.expected_blob_sha
    ):
        raise IntegrityViolation(
            "Recorded recipe bytes differ from their source identity"
        )
    if candidate_identity(candidate) != candidate.candidate_sha256:
        raise IntegrityViolation("Recorded candidate identity is invalid")


def verify_candidate(candidate: ExtractionCandidate) -> None:
    verify_recorded_candidate(candidate)
    with stored_data_errors():
        _validate_contract(candidate.contract)


def _validate_contract(contract: ValidationInput) -> None:
    """Check the fixed source, shape and question contract independently of prompts."""
    if contract.manifest_json is None:
        raise InvalidRequest(
            "extraction candidate requires a pinned snapshot manifest",
            code="extraction.candidate.manifest_required",
        )
    if contract.candidate_tree_sha256 is None and (
        contract.candidate_owned_paths or contract.candidate_source_hashes
    ):
        raise InvalidRequest(
            "extraction candidate source changes need a candidate-tree identity",
            code="extraction.candidate.source_tree_required",
        )
    if contract.abox.content:
        raise InvalidRequest(
            "extraction candidate must start with an empty instance graph",
            code="extraction.candidate.empty_abox_required",
        )
    if not contract.policy.require_shapes or contract.shapes is None:
        raise InvalidRequest(
            "extraction candidate requires pinned SHACL shapes",
            code="extraction.candidate.shapes_required",
        )
    if contract.policy.scope != "document":
        raise InvalidRequest(
            "one-record extraction candidate requires document scope",
            code="extraction.candidate.document_scope_required",
        )
    if not contract.cqs or any(
        cq.module_id not in contract.cq_catalogues for cq in contract.cqs
    ):
        raise InvalidRequest(
            "extraction candidate requires pinned competency questions",
            code="extraction.candidate.questions_required",
        )
    for module_id, source in contract.cq_catalogues.items():
        issue = pinned_cq_catalogue_issue(module_id, source, contract.cqs)
        if issue is not None:
            raise InvalidRequest(issue, code="extraction.candidate.catalogue_mismatch")


def _recorded_contract_identity(
    contract: ValidationInput, versions: Mapping[str, str]
) -> str:
    """Check file and manifest addresses before hashing recorded contract facts."""
    files = (
        *contract.modules,
        contract.abox,
        *((contract.shapes,) if contract.shapes else ()),
        *(fixture.abox for fixture in contract.accepted_examples),
        *contract.cq_catalogues.values(),
        *contract.candidate_shape_modules,
    )
    hashes: dict[str, str] = {}
    for file in files:
        if digest(file.content) != file.sha256 or file.path in hashes:
            raise IntegrityViolation("Recorded extraction file identity is invalid")
        hashes[file.path] = file.sha256
    if contract.manifest_json is None:
        raise IntegrityViolation("Recorded extraction manifest is missing")
    from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest

    with stored_data_errors():
        manifest = SnapshotManifest.model_validate_json(contract.manifest_json)
    if manifest.closure_sha256 != contract.closure_sha256:
        raise IntegrityViolation("Recorded extraction closure identity is invalid")
    hashes["@manifest"] = digest(contract.manifest_json)
    if contract.candidate_tree_sha256 is not None:
        if (
            json_sha256(dict(contract.candidate_source_hashes))
            != contract.candidate_tree_sha256
        ):
            raise IntegrityViolation(
                "Recorded extraction candidate tree identity is invalid"
            )
        hashes["@candidate_tree"] = contract.candidate_tree_sha256
    elif {(file.path, file.sha256) for file in contract.modules} != set(
        manifest.ontology_source_hashes.items()
    ):
        raise IntegrityViolation(
            "Recorded extraction modules disagree with the frozen manifest"
        )
    return recorded_report_identity(contract, versions, hashes)
