"""Present GTA discovery for explicitly selected connection identities."""

from __future__ import annotations

import logging
from typing import Any, Literal, get_args

from gta.capabilities import (
    ProviderType,
    list_registered_model_capabilities,
)
from gta.completion import Credentials, connection_capabilities
from gta.completion.errors import GTAProviderError
from gta.model_filter import is_text_generation_candidate
from pydantic import ValidationError

from datamodel_workflow.connections.models import ConnectionUnavailable, Provider
from datamodel_workflow.core.usage import ConnectionRoutingPolicy
from datamodel_workflow.runtime.connection_policy import require_route
from datamodel_workflow.runtime.connections import ConnectionService
from datamodel_workflow.runtime.completion_config import (
    DEFAULT_SYNTHETIC_COMPLETION,
    SYNTHETIC_COMPLETIONS,
)
from datamodel_workflow.runtime.runner_service import RunnerService
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.runtime.provider import validate_selection

logger = logging.getLogger(__name__)


InstallationCredentials = dict[ProviderType, Credentials]


def _completion_selection(
    provider: str,
    model: str,
    connection_id: str,
    connection_mode: Literal["api", "local"] = "api",
) -> CompletionSelection | None:
    """Project discovery onto the same exact selection accepted by preparation."""
    if not is_text_generation_candidate(model, provider):
        return None
    try:
        selection = CompletionSelection.model_validate(
            {
                "provider": provider,
                "model": model,
                "connection_id": connection_id,
                "connection_mode": connection_mode,
            }
        )
        validate_selection(selection)
    except (ValidationError, InvalidRequest):
        return None
    synthetic = SYNTHETIC_COMPLETIONS.get(selection.provider)
    capabilities = connection_capabilities(
        selection.provider,
        synthetic.connection_mode if synthetic else selection.connection_mode,
    )
    return selection if capabilities.supported is True else None


async def connection_models(provider: ProviderType, credentials: Credentials) -> Any:
    """Live text models for one personal connection; None when the provider fails."""
    try:
        return await list_registered_model_capabilities(
            credentials_by_provider={provider: credentials},
            prefer_live=True,
            text_generation_only=True,
        )
    except GTAProviderError:
        return None


async def _provider_catalog(
    provider: ProviderType,
    credentials: Credentials,
    *,
    prefer_live: bool,
    text_generation_only: bool,
    connection_id: str,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    try:
        capabilities = await list_registered_model_capabilities(
            credentials_by_provider={provider: credentials},
            prefer_live=prefer_live,
            text_generation_only=text_generation_only,
        )
    except GTAProviderError as error:
        # The browser receives an error category, never SDK exceptions or credentials.
        logger.warning(
            "Model discovery failed for %s (%s).", provider, type(error).__name__
        )
        return [], {"status": "unavailable", "error": type(error).__name__}
    models = [
        {
            "input_name": caps.model_name,
            "display_name": caps.display_name,
            "provider": caps.provider,
            "provider_model_id": caps.model_name,
            "context_window_tokens": caps.context_window_tokens,
            "max_output_tokens": caps.max_output_tokens,
            "supports_tools": caps.supports_tools,
            "capability_source": caps.source,
            "selection": selection,
            "is_available": selection is not None,
        }
        for caps in capabilities
        if not text_generation_only
        or is_text_generation_candidate(caps.model_name, caps.provider)
        for selection in [
            _completion_selection(caps.provider, caps.model_name, connection_id)
        ]
    ]
    return models, {"status": "available"}


async def build_model_catalog(
    *,
    use_case: str = "general",
    text_generation_only: bool | None = None,
    prefer_live_capabilities: bool = False,
    connection_id: str = "installation",
    owner_id: str | None = None,
    personal_connections: ConnectionService | None = None,
    routing_policy: ConnectionRoutingPolicy | None = None,
    installation_credentials: dict[ProviderType, Credentials] | None = None,
) -> dict[str, Any]:
    policy = routing_policy or ConnectionRoutingPolicy()
    if connection_id != "installation":
        require_route("personal", policy)
    use_case = use_case.strip().lower()
    if use_case not in {"general", "ontology", "ner"}:
        use_case = "general"
    generation_only = (
        use_case != "general" if text_generation_only is None else text_generation_only
    )
    if connection_id != "installation" and (
        owner_id is None or personal_connections is None
    ):
        raise IntegrityViolation(
            "personal connections require an authorized thread catalogue"
        )
    supported = set(get_args(Provider))
    models: list[dict[str, Any]] = []
    status = {provider: {"status": "not_configured"} for provider in sorted(supported)}
    connection_status: dict[str, dict[str, str]] = {}
    if connection_id != "installation":
        assert personal_connections is not None and owner_id is not None
        connection = await personal_connections.metadata(owner_id, connection_id)
        if connection is None or connection.status != "active":
            raise ConnectionUnavailable(
                "connection_unavailable", code="connection.unavailable"
            )
        if connection.provider in supported:
            credential = await personal_connections.credentials(
                owner_id,
                connection.id,
                connection.provider,
            )
            entries, state = await _provider_catalog(
                connection.provider,
                credential,
                prefer_live=prefer_live_capabilities,
                text_generation_only=generation_only,
                connection_id=connection.id,
            )
            current = await personal_connections.metadata(owner_id, connection.id)
            if current is None or current.status != "active":
                raise ConnectionUnavailable(
                    "connection_unavailable", code="connection.unavailable"
                )
            connection_status[connection.id] = state
            status[connection.provider] = state
            models.extend(
                {
                    **entry,
                    "connection_id": connection.id,
                    "connection_label": connection.label,
                }
                for entry in entries
            )
    if connection_id == "installation" and "installation" in policy.allowed_routes:
        for provider, credential in sorted((installation_credentials or {}).items()):
            entries, state = await _provider_catalog(
                provider,
                credential,
                prefer_live=prefer_live_capabilities,
                text_generation_only=generation_only,
                connection_id="installation",
            )
            status[provider] = state
            models.extend(
                {
                    **entry,
                    "connection_id": "installation",
                    "connection_label": "Installation",
                }
                for entry in entries
            )
    synthetic = DEFAULT_SYNTHETIC_COMPLETION
    if generation_only and connection_id == synthetic.connection_id:
        models.append(
            {
                "input_name": synthetic.model,
                "provider_model_id": synthetic.model,
                "provider": synthetic.provider,
                "connection_id": synthetic.connection_id,
                "connection_label": "Installation",
                "display_name": "Test mode (scripted results)",
                "context_window_tokens": None,
                "max_output_tokens": None,
                "supports_tools": False,
                "capability_source": "synthetic",
                "is_available": True,
                "selection": _completion_selection(
                    synthetic.provider, synthetic.model, synthetic.connection_id
                ),
            }
        )
    models.sort(
        key=lambda entry: (
            entry["provider"],
            entry["provider_model_id"],
            entry["connection_id"],
        )
    )
    default_model = (
        synthetic.model
        if connection_id == synthetic.connection_id and generation_only
        else None
    )
    default_provider = synthetic.provider if default_model is not None else None
    return {
        "use_case": use_case,
        "default_model": default_model,
        "default_provider": default_provider,
        "models": models,
        "provider_status": status,
        "connection_status": connection_status,
    }


async def build_local_model_catalog(
    *,
    use_case: str,
    text_generation_only: bool | None = None,
    owner_id: str,
    device_id: str,
    runners: RunnerService,
    routing_policy: ConnectionRoutingPolicy | None = None,
) -> dict[str, Any]:
    """Present only the selected device's verified provider catalogue."""
    generation_only = (
        use_case != "general" if text_generation_only is None else text_generation_only
    )
    require_route("local", routing_policy or ConnectionRoutingPolicy())
    device = await runners.catalogue(owner_id, device_id)
    if device is None:
        raise ConnectionUnavailable(
            "connection_unavailable", code="connection.unavailable"
        )
    models: list[dict[str, Any]] = []
    status: dict[str, dict[str, str]] = {}
    for provider in device["reported_providers"]:
        ready = provider["ready"]
        status[provider["provider"]] = {
            "status": "available" if ready else "unavailable"
        }
        if not ready:
            continue
        models.extend(
            {
                "input_name": model["id"],
                "display_name": model.get("label") or model["id"],
                "provider_model_id": model["id"],
                "provider": provider["provider"],
                "connection_id": device_id,
                "connection_mode": "local",
                "connection_label": device["label"],
                "selection": selection,
                "is_available": selection is not None,
                "context_window_tokens": None,
                "max_output_tokens": None,
                "supports_tools": False,
                "capability_source": "local_cli",
            }
            for model in provider["models"]
            if not generation_only
            or is_text_generation_candidate(model["id"], provider["provider"])
            for selection in [
                _completion_selection(
                    provider["provider"], model["id"], device_id, "local"
                )
            ]
        )
    return {
        "use_case": use_case,
        "default_model": None,
        "default_provider": None,
        "models": sorted(
            models, key=lambda item: (item["provider"], item["provider_model_id"])
        ),
        "provider_status": status,
        "connection_status": {
            device_id: {
                "status": "available"
                if any(model["is_available"] for model in models)
                else "unavailable"
            }
        },
    }
