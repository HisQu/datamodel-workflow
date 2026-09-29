from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from .ontology_refs import OntologyRef


class OntologyPrompts(BaseModel):
    system: str = ""
    user: str = ""


class OntologyGeneratedData(BaseModel):
    explanation: str = ""
    tbox: str = ""
    abox: str = ""
    prompts: OntologyPrompts = Field(default_factory=OntologyPrompts)
    generation_placeholder: bool = False
    ontology_ref: Optional[OntologyRef] = Field(default=None, alias="ontologyRef")
    prompt_token_report: dict[str, Any] = Field(
        default_factory=dict,
        alias="promptTokenReport",
    )
    ontology_context: dict[str, Any] = Field(
        default_factory=dict,
        alias="ontologyContext",
    )
