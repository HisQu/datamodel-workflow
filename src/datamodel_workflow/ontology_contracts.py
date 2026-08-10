from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from .ontology_refs import OntologyRef, OntologyVersionIdentity


class OntologyPrompts(BaseModel):
    system: str = ""
    user: str = ""


class OntologyGeneratedData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    explanation: str = ""
    tbox: str = ""
    abox: str = ""
    raw_ttl_output: str = Field(default="", alias="rawTtlOutput")
    timing_scopes: dict[str, Any] = Field(
        default_factory=dict,
        alias="timingScopes",
    )
    prompts: OntologyPrompts = Field(default_factory=OntologyPrompts)
    stage_prompts: dict[str, OntologyPrompts] = Field(
        default_factory=dict,
        alias="stagePrompts",
    )
    generation_placeholder: bool = False
    ontology_ref: Optional[OntologyRef] = Field(default=None, alias="ontologyRef")
    prompt_token_report: dict[str, Any] = Field(
        default_factory=dict,
        alias="promptTokenReport",
    )
    provider_run_metadata: dict[str, Any] = Field(
        default_factory=dict,
        alias="providerRunMetadata",
    )
    annotation_override_used: bool = Field(
        default=False,
        alias="annotationOverrideUsed",
    )
    examples_used: int = 0
    context_example_provenance: list[dict[str, str]] = Field(
        default_factory=list,
        alias="contextExampleProvenance",
    )
    ontology_context: dict[str, Any] = Field(
        default_factory=dict,
        alias="ontologyContext",
    )


class OntologyGenerationTerminalResult(BaseModel):
    success: bool
    message: str
    data: Optional[OntologyGeneratedData] = None
    ontology_id: Optional[str] = None


class OntologyGenerationAttempt(BaseModel):
    """One OPA generation attempt retained for diagnostic artifact capture."""

    attempt: int
    success: bool
    error: str | None = None
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class OntologyGenerationOutcome(BaseModel):
    """Typed OPA result that keeps failure diagnostics outside generated data."""

    data: OntologyGeneratedData | None = None
    error: str | None = None
    diagnostics: dict[str, Any] = Field(default_factory=dict)
    attempts: list[OntologyGenerationAttempt] = Field(default_factory=list)


class OntologyGenerateStartResponse(BaseModel):
    success: bool
    message: str
    session_id: str
    ontology_id: str
    worker_timeout_seconds: int
    ontology_identity: OntologyVersionIdentity
    include_annotations: bool
    use_only_existing_ontology_terms: bool
    allow_text_interpretation: bool
    context_mode_requested: Literal["rag", "full_ontology"]
    context_mode_effective: Literal["rag", "full_ontology"]
    context_mode_threshold_tokens: int
    context_mode_estimated_ontology_tokens: int
    context_mode_context_window_tokens: Optional[int]
    context_mode_context_window_source: str
    context_mode_token_count_source: str
    context_mode_context_exceeded: bool
    context_mode_show_overflow_warning: bool


class OntologyProgressResponse(BaseModel):
    success: bool
    step: Optional[str] = None
    percent: Optional[float] = None
    result: Optional[OntologyGenerationTerminalResult] = None
    message: Optional[str] = None


class OntologyOPARequestPayload(BaseModel):
    userID: str
    regID: str
    message: str
    min_version: Optional[str] = None
    ttl_file_processed: str
    context_mode: Literal["rag", "full_ontology"]
    use_only_existing_ontology_terms: bool = False
    allow_text_interpretation: bool = False
    include_annotations: bool = True
    ontology_ref: Optional[OntologyRef] = None
    stage1_prompt_assembly: Optional[dict[str, Any]] = None
    annotation_override: Optional[dict[str, Any]] = None
    ontology_example_limit: Optional[int] = Field(default=None, ge=0)
    max_output_tokens: Optional[int] = Field(default=None, ge=1)
    output_safety_margin_tokens: int = Field(default=4_096, ge=0)
    require_exact_prompt_tokens: bool = False


def _extract_payload_message(payload: dict) -> Optional[str]:
    for key in ("error", "detail", "reason", "message"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return None


def _coerce_prompts(value: Any) -> OntologyPrompts:
    if isinstance(value, dict):
        return OntologyPrompts(
            system=str(value.get("system") or ""),
            user=str(value.get("user") or ""),
        )
    return OntologyPrompts()


def _coerce_stage_prompts(value: Any) -> dict[str, OntologyPrompts]:
    """Normalize stage-keyed OPA prompt captures for DMW persistence boundaries.

    :param value: Dynamic OPA response field.
    :return: Prompt bundles keyed by stable stage name.
    """
    if not isinstance(value, dict):
        return {}
    return {
        str(stage): _coerce_prompts(bundle)
        for stage, bundle in value.items()
        if isinstance(stage, str) and isinstance(bundle, dict)
    }


def _coerce_generated_data(payload: Any) -> Optional[OntologyGeneratedData]:
    if not isinstance(payload, dict):
        return None
    if not all(key in payload for key in ("explanation", "tbox", "abox")):
        return None

    return OntologyGeneratedData(
        explanation=str(payload.get("explanation") or ""),
        tbox=str(payload.get("tbox") or ""),
        abox=str(payload.get("abox") or ""),
        rawTtlOutput=str(payload.get("rawTtlOutput") or ""),
        timingScopes=payload.get("timingScopes") or {},
        prompts=_coerce_prompts(payload.get("prompts")),
        stagePrompts=_coerce_stage_prompts(payload.get("stagePrompts")),
        ontologyRef=payload.get("ontologyRef") or payload.get("ontology_ref"),
        promptTokenReport=payload.get("promptTokenReport") or {},
        providerRunMetadata=payload.get("providerRunMetadata") or {},
        annotationOverrideUsed=bool(payload.get("annotationOverrideUsed")),
        examples_used=int(payload.get("examples_used") or 0),
        contextExampleProvenance=payload.get("contextExampleProvenance") or [],
        ontologyContext=payload.get("ontologyContext") or {},
    )


def _failure_diagnostics(raw_result: dict[str, Any]) -> dict[str, Any]:
    """Select raw OPA artifacts that remain meaningful after a failure.

    :param raw_result: Dynamic raw OPA response.
    :return: JSON-safe observability fields without generated ontology data.
    """
    fields = (
        "designerResponse",
        "rawTtlOutput",
        "rawTtlOutputObserved",
        "timingScopes",
        "prompts",
        "stagePrompts",
        "ontologyContext",
        "promptTokenReport",
        "providerRunMetadata",
        "contextExampleProvenance",
        "errorCode",
        "providerStage",
        "provider",
        "model",
        "timeoutSeconds",
        "status",
    )
    return {key: raw_result[key] for key in fields if key in raw_result}


def normalize_ontology_generation_payload(raw_result: Any) -> OntologyGenerationOutcome:
    """Normalize one OPA response without losing its terminal diagnostics.

    :param raw_result: Dynamic raw OPA response.
    :return: Typed success/failure outcome suitable for retry orchestration.
    """
    if not isinstance(raw_result, dict):
        return OntologyGenerationOutcome(
            error=(
                "Ontology generation returned invalid type: "
                f"{type(raw_result).__name__}"
            )
        )

    if raw_result.get("error"):
        return OntologyGenerationOutcome(
            error=str(raw_result["error"]),
            diagnostics=_failure_diagnostics(raw_result),
        )

    candidate = _coerce_generated_data(raw_result.get("result"))
    if candidate:
        return OntologyGenerationOutcome(data=candidate)

    candidate = _coerce_generated_data(raw_result.get("data"))
    if candidate:
        return OntologyGenerationOutcome(data=candidate)

    candidate = _coerce_generated_data(raw_result)
    if candidate:
        return OntologyGenerationOutcome(data=candidate)

    if raw_result.get("status") == "error":
        return OntologyGenerationOutcome(
            error=_extract_payload_message(raw_result) or "Ontology generation failed.",
            diagnostics=_failure_diagnostics(raw_result),
        )

    if raw_result.get("success") is False:
        return OntologyGenerationOutcome(
            error=_extract_payload_message(raw_result) or "Ontology generation failed.",
            diagnostics=_failure_diagnostics(raw_result),
        )

    known_keys = ", ".join(sorted(raw_result.keys())) if raw_result else "<empty>"
    return OntologyGenerationOutcome(
        error=(
            "Ontology generation returned unexpected response format. "
            f"Received keys: {known_keys}"
        ),
        diagnostics=_failure_diagnostics(raw_result),
    )


def build_ontology_generation_request_data(
    *,
    user_id: str,
    regest_id: str,
    user_input: str,
    min_example_version: Optional[str],
    ttl_content: str,
    context_mode: Literal["rag", "full_ontology"],
    use_only_existing_ontology_terms: Optional[bool],
    allow_text_interpretation: Optional[bool],
    include_annotations: Optional[bool],
    ontology_example_limit: Optional[int] = None,
    max_output_tokens: Optional[int] = None,
    output_safety_margin_tokens: int = 4_096,
    require_exact_prompt_tokens: bool = False,
    ontology_ref: Optional[OntologyRef] = None,
    stage1_prompt_assembly: Optional[dict[str, Any]] = None,
    annotation_override: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    payload = OntologyOPARequestPayload(
        userID=user_id,
        regID=regest_id,
        message=user_input,
        min_version=min_example_version,
        ttl_file_processed=ttl_content,
        context_mode=context_mode,
        use_only_existing_ontology_terms=bool(use_only_existing_ontology_terms),
        allow_text_interpretation=bool(allow_text_interpretation),
        include_annotations=(
            True if include_annotations is None else bool(include_annotations)
        ),
        ontology_ref=ontology_ref,
        stage1_prompt_assembly=stage1_prompt_assembly,
        annotation_override=annotation_override,
        ontology_example_limit=ontology_example_limit,
        max_output_tokens=max_output_tokens,
        output_safety_margin_tokens=output_safety_margin_tokens,
        require_exact_prompt_tokens=require_exact_prompt_tokens,
    )
    return payload.model_dump()
