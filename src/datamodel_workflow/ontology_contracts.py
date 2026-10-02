from __future__ import annotations


from pydantic import BaseModel, Field

from .ontology.ontology_references import OntologyRef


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
