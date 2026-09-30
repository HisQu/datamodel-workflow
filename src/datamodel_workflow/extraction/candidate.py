"""Content-addressed extraction inputs; preparation grants no release authority."""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from ..content_hash import json_sha256, utf8_sha256
from ..errors import InvalidRequest
from ..generation.pipelines import resolve_installed_pipeline
from ..generation.prompts import PromptSet, PromptSource, ResolvedPromptSet, personal_prompt_path, prepare_prompt, parse_prompt_set, resolve_prompt_blocks
from ..threads.models import ModellingDraftRef
from ..validation.catalogue import pinned_cq_catalogue_issue
from ..validation.identity import report_identity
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


def _validate_contract(contract: ValidationInput) -> None:
    """Check the fixed source, shape and question contract independently of prompts."""
    if contract.manifest_json is None:
        raise ValueError("extraction candidate requires a pinned snapshot manifest")
    if contract.candidate_tree_sha256 is None and (
        contract.candidate_owned_paths or contract.candidate_source_hashes
    ):
        raise ValueError("extraction candidate source changes need a candidate-tree identity")
    if contract.abox.content:
        raise ValueError("extraction candidate must start with an empty instance graph")
    if not contract.policy.require_shapes or contract.shapes is None:
        raise ValueError("extraction candidate requires pinned SHACL shapes")
    if contract.policy.scope != "document":
        raise ValueError("one-record extraction candidate requires document scope")
    if not contract.cqs or any(
        cq.module_id not in contract.cq_catalogues for cq in contract.cqs
    ):
        raise ValueError("extraction candidate requires pinned competency questions")
    for module_id, source in contract.cq_catalogues.items():
        issue = pinned_cq_catalogue_issue(module_id, source, contract.cqs)
        if issue is not None:
            raise ValueError(issue)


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
        raise ValueError("selected personal prompt path differs from its set ID")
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
) -> tuple[ResolvedPromptSet, str, str, str, str | None]:
    _validate_contract(contract)
    if recorded_prompt_sha256 is not None:
        if frozen_prompt is None or json_sha256(frozen_prompt.model_dump(mode="json")) != recorded_prompt_sha256:
            raise ValueError("recorded extraction prompt differs from its resolved identity")
        prompt_set = ResolvedPromptSet.model_validate(frozen_prompt.model_dump())
    else:
        authored = _resolve_authored_prompt(prompt_source, prompt_text, frozen_prompt)
        resolve_installed_pipeline(authored, "extraction")
        prompt_set = ResolvedPromptSet.model_validate(authored.model_dump())
    resolved_prompt_sha256 = None if legacy else json_sha256(prompt_set.model_dump(mode="json"))
    prompt_sha256 = utf8_sha256(prompt_text)
    contract_sha256, _ = report_identity(contract)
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
    prompt_set, prompt_sha256, contract_sha256, candidate_sha256, resolved_prompt_sha256 = _identities(
        prompt_source, prompt_text, frozen_contract, model_draft, frozen_prompt,
    )
    return ExtractionCandidate(
        prompt_source=prompt_source, prompt_text=prompt_text, prompt_set=prompt_set,
        contract=frozen_contract, prompt_sha256=prompt_sha256,
        contract_sha256=contract_sha256, candidate_sha256=candidate_sha256,
        model_draft=model_draft, resolved_prompt_sha256=resolved_prompt_sha256,
    )


def verify_candidate(candidate: ExtractionCandidate) -> None:
    """Reject nested mutable contract edits before an extraction run."""
    if candidate.authority != "draft":
        raise ValueError("extraction candidate has unsupported authority")
    try:
        prompt_set, prompt_sha256, contract_sha256, candidate_sha256, resolved_prompt_sha256 = _identities(
            candidate.prompt_source, candidate.prompt_text, candidate.contract,
            candidate.model_draft, candidate.prompt_set,
            recorded_prompt_sha256=candidate.resolved_prompt_sha256,
            legacy=candidate.resolved_prompt_sha256 is None,
        )
    except InvalidRequest as error:
        raise ValueError("extraction candidate pinned prompt facts changed after preparation") from error
    if (
        candidate.prompt_set != prompt_set
        or candidate.resolved_prompt_sha256 != resolved_prompt_sha256
        or candidate.prompt_sha256 != prompt_sha256
        or candidate.contract_sha256 != contract_sha256
        or candidate.candidate_sha256 != candidate_sha256
    ):
        raise ValueError("extraction candidate inputs changed after preparation")
