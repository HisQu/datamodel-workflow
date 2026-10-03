from __future__ import annotations


import json
from typing import Any

from pydantic import BaseModel, Field

from datamodel_workflow.generation_placeholders import is_generation_placeholder_entry

from datamodel_workflow.datamodel.sources.references import OntologyRef


class OntologyPrompts(BaseModel):
    system: str = ""
    user: str = ""


class ContextFallbackReport(BaseModel):
    did_fallback: bool | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    applied: list[str] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    dropped: list[str] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    reference_original_tokens: int | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    reference_final_tokens: int | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    examples_original_tokens: int | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    examples_final_tokens: int | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    final_context_tokens: int | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    limit_tokens: int | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class PromptStageTokenReport(BaseModel):
    contextFallback: ContextFallbackReport | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class OntologyPromptTokenReport(BaseModel):
    stage1: PromptStageTokenReport | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class OntologyGeneratedData(BaseModel):
    explanation: str = ""
    tbox: str = ""
    abox: str = ""
    prompts: OntologyPrompts = Field(default_factory=OntologyPrompts)
    generation_placeholder: bool = False
    ontology_ref: OntologyRef | None = Field(default=None, alias="ontologyRef")
    prompt_token_report: OntologyPromptTokenReport = Field(
        default_factory=OntologyPromptTokenReport,
        alias="promptTokenReport",
    )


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


def build_generated_data_from_entry(ontology_entry: Any) -> OntologyGeneratedData:
    """Project a stored ontology entry with its historical prompt and source fields."""

    def get_field(name: str, default: Any = None) -> Any:
        if isinstance(ontology_entry, dict):
            return ontology_entry.get(name, default)
        return getattr(ontology_entry, name, default)

    prompts = coerce_prompts_payload(get_field("prompts"))
    prompt_token_report = get_field("prompt_token_report") or get_field(
        "promptTokenReport"
    )
    if not isinstance(prompt_token_report, (dict, OntologyPromptTokenReport)):
        prompt_token_report = {}
    ontology_ref = get_field("ontology_ref") or get_field("ontologyRef")

    return OntologyGeneratedData.model_validate(
        {
            "explanation": get_field("explanation", ""),
            "tbox": get_field("tbox", ""),
            "abox": get_field("abox", ""),
            "prompts": prompts,
            "generation_placeholder": is_generation_placeholder_entry(ontology_entry),
            "ontologyRef": ontology_ref,
            "promptTokenReport": prompt_token_report,
        }
    )
