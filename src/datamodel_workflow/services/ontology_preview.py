from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

from ..api_models import OntologyPromptPreviewRequest
from .ontology_identity import resolve_tag_ontology_identity

PROMPT_PREVIEW_INFLIGHT: dict[str, asyncio.Task] = {}


def prompt_preview_request_key(
    *,
    user_id: str,
    regest_id: str,
    branch_slug: str,
    ontology_version: str,
    user_input: str,
    min_example_version: str | None,
    model_name: str,
    provider: str,
    context_mode: str,
    include_annotations: bool,
    use_only_existing_ontology_terms: bool,
    allow_text_interpretation: bool,
    ontology_ref: Any,
) -> str:
    ref_payload = (
        ontology_ref.model_dump()
        if hasattr(ontology_ref, "model_dump")
        else ontology_ref
    )
    payload = {
        "user_id": user_id,
        "regest_id": regest_id,
        "branch_slug": branch_slug,
        "ontology_version": ontology_version,
        "user_input": user_input,
        "min_example_version": min_example_version,
        "model_name": model_name,
        "provider": provider,
        "context_mode": context_mode,
        "include_annotations": include_annotations,
        "use_only_existing_ontology_terms": use_only_existing_ontology_terms,
        "allow_text_interpretation": allow_text_interpretation,
        "ontology_ref": ref_payload,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def prompt_preview_response(
    *,
    preview: dict[str, Any],
    request: OntologyPromptPreviewRequest,
) -> dict[str, Any]:
    prompt_token_report = preview.get("promptTokenReport", {})
    stage1_report = (
        prompt_token_report.get("stage1", {})
        if isinstance(prompt_token_report, dict)
        else {}
    )
    return {
        "success": True,
        "model_name": request.model_name,
        "provider": request.provider,
        "ontology_identity": request.ontology_identity.model_dump(),
        "ontology_version": request.ontology_version,
        "context_mode": request.context_mode,
        "prompt_token_report": prompt_token_report,
        "estimated_prompt_tokens": (
            stage1_report.get("requested_total_tokens")
            or stage1_report.get("total_tokens")
        ),
        "requested_prompt_tokens": stage1_report.get("requested_total_tokens"),
        "effective_prompt_tokens": (
            stage1_report.get("effective_total_tokens")
            or stage1_report.get("total_tokens")
        ),
        "context_examples_used": preview.get("contextExamplesUsed", 0),
        "reference_ontology_chars": preview.get("referenceOntologyChars", 0),
        "estimate_kind": preview.get("estimateKind"),
        "rag_cache_ready": preview.get("ragCacheReady"),
        "live_ontology_retrieval_used": preview.get("liveOntologyRetrievalUsed"),
    }


async def preview_ontology_prompt(
    *,
    request: OntologyPromptPreviewRequest,
    user_id: str,
) -> dict[str, Any]:
    ontology_identity = await resolve_tag_ontology_identity(
        ontology_identity=request.ontology_identity,
    )
    from opa.nlp_ont_pipeline import preview_ontology_stage1_prompt

    request_key = prompt_preview_request_key(
        user_id=user_id,
        regest_id=request.regest_id,
        branch_slug=ontology_identity.branch_slug,
        ontology_version=ontology_identity.version,
        user_input=request.user_input,
        min_example_version=request.min_example_version,
        model_name=request.model_name,
        provider=request.provider,
        context_mode=request.context_mode,
        include_annotations=request.include_annotations,
        use_only_existing_ontology_terms=bool(request.use_only_existing_ontology_terms),
        allow_text_interpretation=bool(request.allow_text_interpretation),
        ontology_ref=ontology_identity.ref,
    )
    task = PROMPT_PREVIEW_INFLIGHT.get(request_key)
    owns_task = task is None
    if task is None:
        task = asyncio.create_task(
            preview_ontology_stage1_prompt(
                user_input=request.user_input,
                regest_id=request.regest_id,
                ontology_ttl_string=ontology_identity.ttl_content,
                min_version_string=request.min_example_version,
                model_name=request.model_name,
                provider=request.provider,
                context_mode=request.context_mode,
                include_annotations=request.include_annotations,
                use_only_existing_ontology_terms=bool(
                    request.use_only_existing_ontology_terms
                ),
                allow_text_interpretation=bool(request.allow_text_interpretation),
                ontology_ref=ontology_identity.ref.model_dump(),
            )
        )
        PROMPT_PREVIEW_INFLIGHT[request_key] = task

    try:
        preview = await task
    finally:
        if owns_task and PROMPT_PREVIEW_INFLIGHT.get(request_key) is task:
            PROMPT_PREVIEW_INFLIGHT.pop(request_key, None)

    return prompt_preview_response(preview=preview, request=request)
