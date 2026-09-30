"""Content-addressed extraction inputs; preparation grants no release authority."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from ..content_hash import json_sha256, utf8_sha256
from ..errors import IntegrityViolation, InvalidRequest, stored_data_errors
from ..datamodel_snapshots.models import PinnedSource, git_blob_sha
from ..generation.pipelines import resolve_installed_pipeline
from ..generation.prompts import PromptSet, PromptSource, ResolvedPromptSet, personal_prompt_path, prepare_prompt, parse_prompt_set, resolve_prompt_blocks
from ..threads.models import ModellingDraftRef
from ..validation.catalogue import pinned_cq_catalogue_issue
from ..validation.identity import digest, recorded_report_identity, report_identity, tool_versions
from ..validation.models import ValidationInput


@dataclass(frozen=True)
class ExtractionCandidate:
    """Frozen draft contract and prompt, before any document or provider call."""

    prompt_source: PromptSource
    prompt_text: str
    prompt_set: ResolvedPromptSet
    contract: ValidationInput
    prompt_sha256: str
    contract_sha256: str
    candidate_sha256: str
    model_draft: ModellingDraftRef | None = None
    authority: Literal["draft"] = "draft"
    resolved_prompt_sha256: str | None = None
    tool_versions: dict[str, str] | None = None


@dataclass(frozen=True)
class MappingCandidate:
    """The same extraction contract for a frozen deterministic recipe, without a prompt."""
    contract: ValidationInput
    contract_sha256: str
    recipe_sha256: str
    candidate_sha256: str
    kind: Literal["mapping"] = "mapping"
    authority: Literal["draft"] = "draft"
    model_draft: None = None
    tool_versions: dict[str, str] | None = None
    recipe_source: PinnedSource | None = None


ExtractionContract = ExtractionCandidate | MappingCandidate


def prepare_mapping_candidate(
    contract: ValidationInput, recipe_sha256: str, *, recipe_source: PinnedSource | None = None,
) -> MappingCandidate:
    _validate_contract(contract)
    frozen = deepcopy(contract)
    versions = tool_versions()
    contract_sha256 = _contract_identity(frozen, versions)
    _verify_recipe_source(recipe_source, recipe_sha256)
    candidate_sha256 = mapping_candidate_sha256(contract_sha256, recipe_sha256,
        recipe_source=recipe_source.model_dump(mode="json") if recipe_source else None)
    return MappingCandidate(frozen, contract_sha256, recipe_sha256, candidate_sha256,
                            tool_versions=versions, recipe_source=recipe_source)


def _contract_identity(contract: ValidationInput, versions: Mapping[str, str]) -> str:
    """Verify content using the engines recorded at candidate preparation."""
    if set(versions) != {"checker", "rdflib", "pyshacl"} or any(
        not isinstance(version, str) or not version.strip() for version in versions.values()
    ):
        raise IntegrityViolation("extraction candidate has incomplete recorded tool versions")
    return report_identity(contract, versions)[0]


def mapping_candidate_sha256(
    contract_sha256: str, recipe_sha256: str, *, recipe_source: Mapping[str, object] | None = None,
) -> str:
    return json_sha256({"kind": "mapping", "authority": "draft",
                        "contract_sha256": contract_sha256, "recipe_sha256": recipe_sha256,
                        **({"recipe_source": dict(recipe_source)} if recipe_source is not None else {})})


def _verify_recipe_source(source: PinnedSource | None, recipe_sha256: str) -> None:
    if source is not None:
        from ..corpus.mapping import MappingRecipe

        if MappingRecipe.model_validate_json(source.content).sha256 != recipe_sha256:
            raise InvalidRequest("Pinned mapping recipe differs from its content identity", code="extraction.candidate.recipe_hash_mismatch")
        if source.expected_blob_sha is not None and git_blob_sha(source.content) != source.expected_blob_sha:
            raise InvalidRequest("Pinned mapping recipe differs from its Git blob identity", code="extraction.candidate.recipe_blob_mismatch")


def _validate_contract(contract: ValidationInput) -> None:
    """Check the fixed source, shape and question contract independently of prompts."""
    if contract.manifest_json is None:
        raise InvalidRequest("extraction candidate requires a pinned snapshot manifest", code="extraction.candidate.manifest_required")
    if contract.candidate_tree_sha256 is None and (
        contract.candidate_owned_paths or contract.candidate_source_hashes
    ):
        raise InvalidRequest("extraction candidate source changes need a candidate-tree identity", code="extraction.candidate.source_tree_required")
    if contract.abox.content:
        raise InvalidRequest("extraction candidate must start with an empty instance graph", code="extraction.candidate.empty_abox_required")
    if not contract.policy.require_shapes or contract.shapes is None:
        raise InvalidRequest("extraction candidate requires pinned SHACL shapes", code="extraction.candidate.shapes_required")
    if contract.policy.scope != "document":
        raise InvalidRequest("one-record extraction candidate requires document scope", code="extraction.candidate.document_scope_required")
    if not contract.cqs or any(
        cq.module_id not in contract.cq_catalogues for cq in contract.cqs
    ):
        raise InvalidRequest("extraction candidate requires pinned competency questions", code="extraction.candidate.questions_required")
    for module_id, source in contract.cq_catalogues.items():
        issue = pinned_cq_catalogue_issue(module_id, source, contract.cqs)
        if issue is not None:
            raise InvalidRequest(issue, code="extraction.candidate.catalogue_mismatch")


def _resolve_authored_prompt(
    prompt_source: PromptSource, prompt_text: str,
    frozen_prompt: PromptSet | ResolvedPromptSet | None,
) -> PromptSet:
    if frozen_prompt is None:
        return prepare_prompt(prompt_text, prompt_source)
    authored = parse_prompt_set(prompt_text)
    if prompt_source.scope == "personal" and prompt_source.path != personal_prompt_path(
        prompt_source.owner_id or "", authored.id,
    ):
        raise InvalidRequest("selected personal prompt path differs from its set ID", code="extraction.candidate.personal_prompt_path_mismatch")
    return resolve_prompt_blocks(authored, prompt_source, frozen=frozen_prompt.resolved_block_sources)


def extraction_candidate_sha256(
    prompt_source: Mapping[str, object], prompt_sha256: str, contract_sha256: str,
    *, model_draft: Mapping[str, object] | None = None, resolved_prompt_sha256: str | None = None,
) -> str:
    """Hash recorded candidate facts without consulting today's prompt or checker."""
    return json_sha256({
        "schema_version": 2 if resolved_prompt_sha256 is not None else 1,
        **({"resolved_prompt_sha256": resolved_prompt_sha256} if resolved_prompt_sha256 is not None else {}),
        "authority": "draft", "prompt_source": dict(prompt_source),
        "prompt_sha256": prompt_sha256, "contract_sha256": contract_sha256,
        **({"model_draft": dict(model_draft)} if model_draft is not None else {}),
    })


def _identities(
    prompt_source: PromptSource, prompt_text: str, contract: ValidationInput,
    model_draft: ModellingDraftRef | None,
    frozen_prompt: PromptSet | ResolvedPromptSet | None = None,
    recorded_prompt_sha256: str | None = None, legacy: bool = False,
    *, versions: Mapping[str, str],
) -> tuple[ResolvedPromptSet, str, str, str, str | None]:
    _validate_contract(contract)
    if recorded_prompt_sha256 is not None:
        if frozen_prompt is None or json_sha256(frozen_prompt.model_dump(mode="json")) != recorded_prompt_sha256:
            raise IntegrityViolation("recorded extraction prompt differs from its resolved identity")
        prompt_set = ResolvedPromptSet.model_validate(frozen_prompt.model_dump())
    else:
        authored = _resolve_authored_prompt(prompt_source, prompt_text, frozen_prompt)
        resolve_installed_pipeline(authored, "extraction")
        prompt_set = ResolvedPromptSet.model_validate(authored.model_dump())
    resolved_prompt_sha256 = None if legacy else json_sha256(prompt_set.model_dump(mode="json"))
    prompt_sha256 = utf8_sha256(prompt_text)
    contract_sha256 = _contract_identity(contract, versions)
    candidate_sha256 = extraction_candidate_sha256(
        prompt_source.model_dump(mode="json"), prompt_sha256, contract_sha256,
        model_draft=model_draft.model_dump(mode="json") if model_draft else None,
        resolved_prompt_sha256=resolved_prompt_sha256,
    )
    return prompt_set, prompt_sha256, contract_sha256, candidate_sha256, resolved_prompt_sha256


def prepare_candidate(
    *, prompt_source: PromptSource, prompt_text: str, contract: ValidationInput,
    model_draft: ModellingDraftRef | None = None,
    frozen_prompt: PromptSet | ResolvedPromptSet | None = None,
) -> ExtractionCandidate:
    """Freeze the exact contract and prompt as a reviewable extraction candidate."""
    frozen_contract = deepcopy(contract)
    versions = tool_versions()
    prompt_set, prompt_sha256, contract_sha256, candidate_sha256, resolved_prompt_sha256 = _identities(
        prompt_source, prompt_text, frozen_contract, model_draft, frozen_prompt,
        versions=versions,
    )
    return ExtractionCandidate(
        prompt_source=prompt_source, prompt_text=prompt_text, prompt_set=prompt_set,
        contract=frozen_contract, prompt_sha256=prompt_sha256,
        contract_sha256=contract_sha256, candidate_sha256=candidate_sha256,
        model_draft=model_draft, resolved_prompt_sha256=resolved_prompt_sha256,
        tool_versions=versions,
    )


def verify_candidate(candidate: ExtractionContract) -> None:
    """Reject nested mutable contract edits before an extraction run."""
    if candidate.authority != "draft":
        raise IntegrityViolation("extraction candidate has unsupported authority")
    if candidate.tool_versions is None:
        raise InvalidRequest("This saved extraction candidate has no recorded checker versions. Prepare a new candidate before running or approving it.", code="extraction.candidate.checker_versions_required")
    if isinstance(candidate, MappingCandidate):
        with stored_data_errors():
            _validate_contract(candidate.contract)
            _verify_recipe_source(candidate.recipe_source, candidate.recipe_sha256)
            contract_sha256 = _contract_identity(candidate.contract, candidate.tool_versions)
        if (candidate.contract_sha256 != contract_sha256
                or candidate.candidate_sha256 != mapping_candidate_sha256(contract_sha256, candidate.recipe_sha256,
                    recipe_source=candidate.recipe_source.model_dump(mode="json") if candidate.recipe_source else None)):
            raise IntegrityViolation("Mapping candidate inputs changed after preparation.")
        return
    with stored_data_errors():
        prompt_set, prompt_sha256, contract_sha256, candidate_sha256, resolved_prompt_sha256 = _identities(
            candidate.prompt_source, candidate.prompt_text, candidate.contract,
            candidate.model_draft, candidate.prompt_set,
            recorded_prompt_sha256=candidate.resolved_prompt_sha256,
            legacy=candidate.resolved_prompt_sha256 is None,
            versions=candidate.tool_versions,
        )
    if (
        candidate.prompt_set != prompt_set
        or candidate.resolved_prompt_sha256 != resolved_prompt_sha256
        or candidate.prompt_sha256 != prompt_sha256
        or candidate.contract_sha256 != contract_sha256
        or candidate.candidate_sha256 != candidate_sha256
    ):
        raise IntegrityViolation("extraction candidate inputs changed after preparation")


def verify_recorded_candidate(candidate: ExtractionContract) -> None:
    """Verify frozen bytes and identities without resolving or checking their semantics."""
    versions = candidate.tool_versions
    if versions is None:
        raise InvalidRequest("This saved extraction candidate has no recorded checker versions. Prepare a new candidate before running or approving it.", code="extraction.candidate.checker_versions_required")
    if (candidate.authority != "draft" or set(versions) != {"checker", "rdflib", "pyshacl"}
            or any(not isinstance(version, str) or not version.strip() for version in versions.values())):
        raise IntegrityViolation("Recorded extraction candidate metadata is invalid")
    if _recorded_contract_identity(candidate.contract, versions) != candidate.contract_sha256:
        raise IntegrityViolation("Recorded extraction contract identity is invalid")
    identity = (_recorded_mapping_identity(candidate) if isinstance(candidate, MappingCandidate)
                else _recorded_prompt_identity(candidate))
    if identity != candidate.candidate_sha256:
        raise IntegrityViolation("Recorded extraction candidate identity is invalid")


def _recorded_contract_identity(contract: ValidationInput, versions: Mapping[str, str]) -> str:
    """Check file and manifest addresses before hashing recorded contract facts."""
    files = (*contract.modules, contract.abox, *((contract.shapes,) if contract.shapes else ()),
             *(fixture.abox for fixture in contract.accepted_examples),
             *contract.cq_catalogues.values(), *contract.candidate_shape_modules)
    hashes: dict[str, str] = {}
    for file in files:
        if digest(file.content) != file.sha256 or file.path in hashes:
            raise IntegrityViolation("Recorded extraction file identity is invalid")
        hashes[file.path] = file.sha256
    if contract.manifest_json is None:
        raise IntegrityViolation("Recorded extraction manifest is missing")
    from ..datamodel_snapshots.models import SnapshotManifest
    with stored_data_errors():
        manifest = SnapshotManifest.model_validate_json(contract.manifest_json)
    if manifest.closure_sha256 != contract.closure_sha256:
        raise IntegrityViolation("Recorded extraction closure identity is invalid")
    hashes["@manifest"] = digest(contract.manifest_json)
    if contract.candidate_tree_sha256 is not None:
        if json_sha256(dict(contract.candidate_source_hashes)) != contract.candidate_tree_sha256:
            raise IntegrityViolation("Recorded extraction candidate tree identity is invalid")
        hashes["@candidate_tree"] = contract.candidate_tree_sha256
    elif {(file.path, file.sha256) for file in contract.modules} != set(manifest.ontology_source_hashes.items()):
        raise IntegrityViolation("Recorded extraction modules disagree with the frozen manifest")
    return recorded_report_identity(contract, versions, hashes)


def _recorded_mapping_identity(candidate: MappingCandidate) -> str:
    with stored_data_errors():
        _verify_recipe_source(candidate.recipe_source, candidate.recipe_sha256)
    return mapping_candidate_sha256(candidate.contract_sha256, candidate.recipe_sha256,
        recipe_source=candidate.recipe_source.model_dump(mode="json") if candidate.recipe_source else None)


def _recorded_prompt_identity(candidate: ExtractionCandidate) -> str:
    if utf8_sha256(candidate.prompt_text) != candidate.prompt_sha256:
        raise IntegrityViolation("Recorded extraction prompt bytes are invalid")
    if (candidate.resolved_prompt_sha256 is not None
            and json_sha256(candidate.prompt_set.model_dump(mode="json")) != candidate.resolved_prompt_sha256):
        raise IntegrityViolation("Recorded resolved extraction prompt identity is invalid")
    return extraction_candidate_sha256(
        candidate.prompt_source.model_dump(mode="json"), candidate.prompt_sha256,
        candidate.contract_sha256,
        model_draft=candidate.model_draft.model_dump(mode="json") if candidate.model_draft else None,
        resolved_prompt_sha256=candidate.resolved_prompt_sha256,
    )
