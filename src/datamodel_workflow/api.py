from __future__ import annotations

from typing import Any, Literal, Optional

from .api_models import OntologyPromptPreviewRequest
from .model_catalog import build_model_catalog


async def preview_ontology(
    *,
    regest_id: str,
    ontology_version: str,
    user_input: str,
    user_id: str,
    branch: str = "main",
    min_example_version: Optional[str] = "1.0.0",
    model_name: str,
    provider: str | None = None,
    context_mode: Literal["rag", "full_ontology"] = "rag",
    use_only_existing_ontology_terms: bool = False,
    allow_text_interpretation: bool = False,
    include_annotations: bool = True,
) -> dict[str, Any]:
    """Assemble and estimate an ontology Stage-1 prompt without running generation."""
    from .services.ontology_preview import preview_ontology_prompt

    request = OntologyPromptPreviewRequest(
        regest_id=regest_id,
        branch=branch,
        ontology_version=ontology_version,
        user_input=user_input,
        min_example_version=min_example_version,
        model_name=model_name,
        **({"provider": provider} if provider is not None else {}),
        context_mode=context_mode,
        use_only_existing_ontology_terms=use_only_existing_ontology_terms,
        allow_text_interpretation=allow_text_interpretation,
        include_annotations=include_annotations,
    )
    return await preview_ontology_prompt(request=request, user_id=user_id)


async def ontology_workspace_diagnostics(
    *,
    branch: str,
    ontology_version: str,
) -> dict[str, Any]:
    """Return haiu workspace and cache diagnostics for one branch-scoped ontology."""
    from .services.ontology_diagnostics import get_ontology_workspace_diagnostics

    return await get_ontology_workspace_diagnostics(
        branch=branch,
        ontology_version=ontology_version,
    )


async def model_catalog(
    *,
    use_case: str = "general",
    prefer_live_capabilities: bool = False,
) -> dict[str, Any]:
    """Return the DMW model catalog for a workflow use case."""
    return await build_model_catalog(
        use_case=use_case,
        prefer_live_capabilities=prefer_live_capabilities,
    )


async def ontology_progress(
    *,
    session_id: str,
    user_id: str,
) -> dict[str, Any] | None:
    """Return a persisted ontology progress session for a user."""
    from .progress_sessions import get_progress

    return await get_progress(session_id=session_id, owner_user_id=user_id)
