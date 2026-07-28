from __future__ import annotations

import json
from typing import Any, Optional

from .generation_placeholders import is_generation_placeholder_entry
from .ontology_contracts import OntologyGeneratedData


def _normalize_prompt_text(value: Any) -> str:
    text = str(value or "")
    # Normalize mixed newline encodings and common double-escaped CR artifacts
    # observed in contracted ontology snippets.
    return (
        text.replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\\r\\n", "\n")
        .replace("\\r", "\n")
    )


def coerce_prompts_payload(raw_prompts: Any) -> dict[str, str]:
    prompts = raw_prompts
    if isinstance(prompts, str):
        try:
            prompts = json.loads(prompts)
        except json.JSONDecodeError:
            prompts = {}

    if not isinstance(prompts, dict):
        return {}

    coerced = {
        "system": _normalize_prompt_text(prompts.get("system")),
        "user": _normalize_prompt_text(prompts.get("user")),
    }
    if not coerced["system"] and not coerced["user"]:
        return {}
    return coerced


def build_generated_data_from_entry(
    ontology_entry: Any,
    *,
    fallback_prompts: Optional[dict[str, str]] = None,
) -> OntologyGeneratedData:
    """Return explanation, tbox, abox and prompts for a given ontology entry, coercing the prompts if necessary. If prompts are not found in the entry, fallback_prompts will be used if provided."""
    raw_prompts = (
        getattr(ontology_entry, "prompts", None)
        if not isinstance(ontology_entry, dict)
        else ontology_entry.get("prompts")
    )
    prompts = coerce_prompts_payload(raw_prompts)
    if not prompts and fallback_prompts:
        prompts = coerce_prompts_payload(fallback_prompts)
    prompt_token_report = (
        getattr(ontology_entry, "prompt_token_report", None)
        or getattr(ontology_entry, "promptTokenReport", None)
        if not isinstance(ontology_entry, dict)
        else ontology_entry.get("prompt_token_report")
        or ontology_entry.get("promptTokenReport")
    )
    if not isinstance(prompt_token_report, dict):
        prompt_token_report = {}
    ontology_context = (
        getattr(ontology_entry, "ontology_context", None)
        or getattr(ontology_entry, "ontologyContext", None)
        if not isinstance(ontology_entry, dict)
        else ontology_entry.get("ontology_context")
        or ontology_entry.get("ontologyContext")
    )
    if not isinstance(ontology_context, dict):
        ontology_context = {}
    ontology_ref = (
        getattr(ontology_entry, "ontology_ref", None)
        or getattr(ontology_entry, "ontologyRef", None)
        if not isinstance(ontology_entry, dict)
        else ontology_entry.get("ontology_ref") or ontology_entry.get("ontologyRef")
    )

    return OntologyGeneratedData.model_validate(
        {
            "explanation": getattr(ontology_entry, "explanation", "")
            if not isinstance(ontology_entry, dict)
            else ontology_entry.get("explanation", ""),
            "tbox": getattr(ontology_entry, "tbox", "")
            if not isinstance(ontology_entry, dict)
            else ontology_entry.get("tbox", ""),
            "abox": getattr(ontology_entry, "abox", "")
            if not isinstance(ontology_entry, dict)
            else ontology_entry.get("abox", ""),
            "prompts": prompts,
            "generation_placeholder": is_generation_placeholder_entry(ontology_entry),
            "ontologyRef": ontology_ref,
            "promptTokenReport": prompt_token_report,
            "ontologyContext": ontology_context,
        }
    )
