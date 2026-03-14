from __future__ import annotations

import json
from typing import Any, Optional

from .ontology_contracts import OntologyGeneratedData


def coerce_prompts_payload(raw_prompts: Any) -> dict[str, str]:
    prompts = raw_prompts
    if isinstance(prompts, str):
        try:
            prompts = json.loads(prompts)
        except json.JSONDecodeError:
            prompts = {}

    if not isinstance(prompts, dict):
        return {}

    return {
        "system": str(prompts.get("system") or ""),
        "user": str(prompts.get("user") or ""),
    }


def build_generated_data_from_entry(
    ontology_entry: Any,
    *,
    fallback_prompts: Optional[dict[str, str]] = None,
) -> OntologyGeneratedData:
    raw_prompts = (
        getattr(ontology_entry, "prompts", None)
        if not isinstance(ontology_entry, dict)
        else ontology_entry.get("prompts")
    )
    prompts = coerce_prompts_payload(raw_prompts)
    if not prompts and fallback_prompts:
        prompts = coerce_prompts_payload(fallback_prompts)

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
        }
    )
