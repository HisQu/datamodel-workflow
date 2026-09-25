"""Content-addressed extraction inputs; preparation grants no release authority."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from ..content_hash import json_sha256, utf8_sha256
from ..generation.pipelines import resolve_installed_pipeline
from ..generation.prompts import PromptSet, PromptSource, prepare_prompt
from ..threads.models import ModellingDraftRef
from ..validation.catalogue import pinned_cq_catalogue_issue
from ..validation.identity import report_identity
from ..validation.models import ValidationInput


@dataclass(frozen=True)
class ExtractionCandidate:
    """Frozen draft contract and prompt, before any document or provider call."""

    prompt_source: PromptSource
    prompt_text: str
    prompt_set: PromptSet
    contract: ValidationInput
    prompt_sha256: str
    contract_sha256: str
    candidate_sha256: str
    model_draft: ModellingDraftRef | None = None
    authority: Literal["draft"] = "draft"


def _identities(
    prompt_source: PromptSource, prompt_text: str, contract: ValidationInput,
    model_draft: ModellingDraftRef | None,
) -> tuple[PromptSet, str, str, str]:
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
    prompt_set = prepare_prompt(prompt_text, prompt_source)
    resolve_installed_pipeline(prompt_set, "extraction")
    prompt_sha256 = utf8_sha256(prompt_text)
    contract_sha256, _ = report_identity(contract)
    candidate_sha256 = json_sha256({
        "schema_version": 1,
        "authority": "draft",
        "prompt_source": prompt_source.model_dump(mode="json"),
        "prompt_sha256": prompt_sha256,
        "contract_sha256": contract_sha256,
        **({"model_draft": model_draft.model_dump(mode="json")} if model_draft else {}),
    })
    return prompt_set, prompt_sha256, contract_sha256, candidate_sha256


def prepare_candidate(
    *, prompt_source: PromptSource, prompt_text: str, contract: ValidationInput,
    model_draft: ModellingDraftRef | None = None,
) -> ExtractionCandidate:
    """Freeze the exact contract and prompt as a reviewable extraction candidate."""
    frozen_contract = deepcopy(contract)
    prompt_set, prompt_sha256, contract_sha256, candidate_sha256 = _identities(
        prompt_source, prompt_text, frozen_contract, model_draft,
    )
    return ExtractionCandidate(
        prompt_source=prompt_source, prompt_text=prompt_text, prompt_set=prompt_set,
        contract=frozen_contract, prompt_sha256=prompt_sha256,
        contract_sha256=contract_sha256, candidate_sha256=candidate_sha256,
        model_draft=model_draft,
    )


def verify_candidate(candidate: ExtractionCandidate) -> None:
    """Reject nested mutable contract edits before an extraction run."""
    if candidate.authority != "draft":
        raise ValueError("extraction candidate has unsupported authority")
    prompt_set, prompt_sha256, contract_sha256, candidate_sha256 = _identities(
        candidate.prompt_source, candidate.prompt_text, candidate.contract,
        candidate.model_draft,
    )
    if (
        candidate.prompt_set != prompt_set
        or candidate.prompt_sha256 != prompt_sha256
        or candidate.contract_sha256 != contract_sha256
        or candidate.candidate_sha256 != candidate_sha256
    ):
        raise ValueError("extraction candidate inputs changed after preparation")
