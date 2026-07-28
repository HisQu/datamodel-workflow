from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import time
from collections import OrderedDict
from typing import Any

from ..api_models import OntologyPromptPreviewRequest
from ..env_utils import parse_positive_int
from .ontology_identity import resolve_tag_ontology_identity

logger = logging.getLogger(__name__)

PROMPT_PREVIEW_CACHE_MAX = 8
PROMPT_PREVIEW_CACHE_TTL_SECONDS = 15 * 60
PROMPT_PREVIEW_CACHE_MAX_CHARS = 2_000_000
PROMPT_PREVIEW_CACHE: OrderedDict[str, dict[str, Any]] = OrderedDict()
PROMPT_PREVIEW_CACHE_TIMESTAMPS: dict[str, float] = {}
PROMPT_PREVIEW_INFLIGHT: dict[str, asyncio.Task] = {}


def prompt_preview_cache_key(
    *,
    user_id: str,
    regest_id: str,
    branch_slug: str,
    ontology_version: str,
    user_input: str,
    min_example_version: str | None,
    model_name: str,
    context_mode: str,
    include_annotations: bool,
    use_only_existing_ontology_terms: bool,
    allow_text_interpretation: bool,
    ontology_example_limit: int | None,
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
        "context_mode": context_mode,
        "include_annotations": include_annotations,
        "use_only_existing_ontology_terms": use_only_existing_ontology_terms,
        "allow_text_interpretation": allow_text_interpretation,
        "ontology_example_limit": ontology_example_limit,
        "ontology_ref": ref_payload,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _cache_ttl_seconds() -> int:
    return parse_positive_int(
        os.getenv("ONTOLOGY_PROMPT_PREVIEW_CACHE_TTL_SECONDS"),
        PROMPT_PREVIEW_CACHE_TTL_SECONDS,
    )


def _cache_max_chars() -> int:
    return parse_positive_int(
        os.getenv("ONTOLOGY_PROMPT_PREVIEW_CACHE_MAX_CHARS"),
        PROMPT_PREVIEW_CACHE_MAX_CHARS,
    )


def _assembly_chars(assembly: dict[str, Any]) -> int:
    return sum(len(str(value or "")) for value in assembly.values())


def is_reusable_prompt_assembly(assembly: Any) -> bool:
    if not isinstance(assembly, dict):
        return False
    estimate_kind = assembly.get("estimate_kind")
    if estimate_kind not in {"cached_rag", "full_ontology"}:
        return False
    return bool(str(assembly.get("reference_ontology_ttl") or "").strip())


def prune_prompt_preview_cache(*, now: float | None = None) -> None:
    current_time = time.monotonic() if now is None else now
    ttl_seconds = _cache_ttl_seconds()
    for cache_key, created_at in list(PROMPT_PREVIEW_CACHE_TIMESTAMPS.items()):
        if current_time - created_at > ttl_seconds:
            PROMPT_PREVIEW_CACHE.pop(cache_key, None)
            PROMPT_PREVIEW_CACHE_TIMESTAMPS.pop(cache_key, None)

    while len(PROMPT_PREVIEW_CACHE) > PROMPT_PREVIEW_CACHE_MAX:
        cache_key, _ = PROMPT_PREVIEW_CACHE.popitem(last=False)
        PROMPT_PREVIEW_CACHE_TIMESTAMPS.pop(cache_key, None)

    max_chars = _cache_max_chars()
    total_chars = sum(_assembly_chars(value) for value in PROMPT_PREVIEW_CACHE.values())
    while PROMPT_PREVIEW_CACHE and total_chars > max_chars:
        cache_key, assembly = PROMPT_PREVIEW_CACHE.popitem(last=False)
        PROMPT_PREVIEW_CACHE_TIMESTAMPS.pop(cache_key, None)
        total_chars -= _assembly_chars(assembly)


def store_prompt_preview_assembly(cache_key: str, assembly: Any) -> None:
    if not is_reusable_prompt_assembly(assembly):
        return
    prune_prompt_preview_cache()
    PROMPT_PREVIEW_CACHE[cache_key] = assembly
    PROMPT_PREVIEW_CACHE_TIMESTAMPS[cache_key] = time.monotonic()
    PROMPT_PREVIEW_CACHE.move_to_end(cache_key)
    prune_prompt_preview_cache()


def pop_prompt_preview_assembly(cache_key: str) -> dict[str, Any] | None:
    prune_prompt_preview_cache()
    PROMPT_PREVIEW_CACHE_TIMESTAMPS.pop(cache_key, None)
    assembly = PROMPT_PREVIEW_CACHE.pop(cache_key, None)
    return assembly if is_reusable_prompt_assembly(assembly) else None


async def await_prompt_preview_assembly(cache_key: str) -> dict[str, Any] | None:
    assembly = pop_prompt_preview_assembly(cache_key)
    if assembly is not None:
        return assembly

    task = PROMPT_PREVIEW_INFLIGHT.get(cache_key)
    if task is None:
        return None

    try:
        preview = await task
    except Exception as exc:
        logger.warning(
            "Matching prompt preview failed before generation reuse: %s", exc
        )
        return None

    assembly = (
        preview.get("stage1PromptAssembly") if isinstance(preview, dict) else None
    )
    return assembly if is_reusable_prompt_assembly(assembly) else None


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
        "context_example_provenance": preview.get(
            "contextExampleProvenance",
            [],
        ),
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

    cache_key = prompt_preview_cache_key(
        user_id=user_id,
        regest_id=request.regest_id,
        branch_slug=ontology_identity.branch_slug,
        ontology_version=ontology_identity.version,
        user_input=request.user_input,
        min_example_version=request.min_example_version,
        model_name=request.model_name,
        context_mode=request.context_mode,
        include_annotations=request.include_annotations,
        use_only_existing_ontology_terms=bool(request.use_only_existing_ontology_terms),
        allow_text_interpretation=bool(request.allow_text_interpretation),
        ontology_example_limit=request.ontology_example_limit,
        ontology_ref=ontology_identity.ref,
    )
    task = PROMPT_PREVIEW_INFLIGHT.get(cache_key)
    owns_task = task is None
    if task is None:
        task = asyncio.create_task(
            preview_ontology_stage1_prompt(
                user_input=request.user_input,
                regest_id=request.regest_id,
                ontology_ttl_string=ontology_identity.ttl_content,
                min_version_string=request.min_example_version,
                model_name=request.model_name,
                context_mode=request.context_mode,
                include_annotations=request.include_annotations,
                use_only_existing_ontology_terms=bool(
                    request.use_only_existing_ontology_terms
                ),
                allow_text_interpretation=bool(request.allow_text_interpretation),
                ontology_ref=ontology_identity.ref.model_dump(),
                ontology_example_limit=request.ontology_example_limit,
            )
        )
        PROMPT_PREVIEW_INFLIGHT[cache_key] = task

    try:
        preview = await task
    finally:
        if owns_task and PROMPT_PREVIEW_INFLIGHT.get(cache_key) is task:
            PROMPT_PREVIEW_INFLIGHT.pop(cache_key, None)

    store_prompt_preview_assembly(cache_key, preview.get("stage1PromptAssembly"))
    return prompt_preview_response(preview=preview, request=request)
