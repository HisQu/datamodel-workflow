"""A server host's capability report (PR-1): the server keys its grant covers, one
profile without a workspace, no agents.

The models and facts are those GTA listed when the key was added, so a report needs no
provider request. Every route promises `tools`: GTA's tool loop calls DMW's tools natively
where its probe saw a native call, emulated otherwise (ADR-0020).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit

from dmw.threads.connector_hub.protocol.capabilities import (
    AccessSetting,
    ApiKind,
    ApiRouteReport,
    ApiRouteStatus,
    CapabilityFact,
    CapabilityReport,
    ModelListSource,
    OfferedModel,
    Platform,
    ProfileReport,
)
from dmw.threads.connector_hub.protocol.values import format_timestamp

if TYPE_CHECKING:
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.threads.server_host.records import StoredServerKey

SERVER_PROFILE: Final = "server_dmw_tools"
"""The one permission profile of a server host: DMW's MCP tools, nothing on any disk."""
SERVER_PLATFORM: Final = Platform(os="dmw-server", arch="none")
API_HOSTS: Final = {
    ApiKind.OPENAI: "api.openai.com",
    ApiKind.ANTHROPIC: "api.anthropic.com",
    ApiKind.GEMINI: "generativelanguage.googleapis.com",
}
GTA_PROVIDERS: Final = {
    ApiKind.OPENAI: "openai",
    ApiKind.ANTHROPIC: "anthropic",
    ApiKind.GEMINI: "google",
    ApiKind.OPENAI_COMPATIBLE: "kisski",
}
"""GTA's provider ID per API kind, as the connector's `apiKinds` names them."""
GTA_FACT_KEYS: Final = {
    "context_window_tokens": "context_tokens",
    "max_output_tokens": "output_tokens",
    "native_tool_calls": "native_tool_calls",
    "thinking": "reasoning",
}
"""GTA's model fact fields and the vocabulary keys they are reported as (CAP-5)."""
GTA_FACT_SOURCES: Final = frozenset({"reported", "probed", "observed"})


def route_host(api: ApiKind, base_url: str | None) -> str:
    return API_HOSTS.get(api) or urlsplit(base_url or "http://unknown.invalid").netloc


def route_report(key: StoredServerKey) -> ApiRouteReport:
    return ApiRouteReport(
        route_id=key.route_id,
        status=ApiRouteStatus.READY,
        problem=None,
        base_url_host=route_host(ApiKind(key.api), key.base_url),
        key_present=True,
        models=[OfferedModel.model_validate(model) for model in key.models],
        models_source=ModelListSource.PROVIDER_LIST,
        models_observed_at=format_timestamp(key.added_at),
        api=ApiKind(key.api),
    )


def capability_report(
    keys: list[StoredServerKey], *, server_version: str, maximum_concurrent_turns: int
) -> CapabilityReport:
    return CapabilityReport(
        connector_version=server_version,
        platform=SERVER_PLATFORM,
        agents=[],
        api_routes=[route_report(key) for key in keys],
        permission_profiles=[
            ProfileReport(
                name=SERVER_PROFILE,
                has_workspace=False,
                read=AccessSetting.DENY,
                write=AccessSetting.DENY,
                execute=AccessSetting.DENY,
                fetch=AccessSetting.DENY,
                skill_servers=[],
            )
        ],
        skill_servers=[],
        maximum_concurrent_turns=maximum_concurrent_turns,
        facts=[CapabilityFact.model_validate(fact) for key in keys for fact in key.facts],
    )


def listed_models_and_facts(
    route_id: str, discovered: dict[str, JsonValue], listed_at: datetime
) -> tuple[list[dict[str, JsonValue]], list[dict[str, JsonValue]]]:
    """The offered models and capability facts of GTA's `capabilities.discover` result;
    an unknown fact is left out, since no evidence is unknown (CAP-1)."""
    observed_at = format_timestamp(listed_at)
    models: list[dict[str, JsonValue]] = []
    facts: list[dict[str, JsonValue]] = [
        _fact(
            route_id,
            None,
            "tools",
            value=True,
            source="reported",
            observed_at=observed_at,
            evidence="gta: tool calls run natively where probed, otherwise emulated",
        )
    ]
    listed = discovered.get("models")
    for model in listed if isinstance(listed, list) else []:
        if not isinstance(model, dict) or not isinstance(model.get("model"), str):
            continue
        model_id = str(model["model"])
        display = model.get("display_name")
        models.append({"model_id": model_id, "display_name": str(display or model_id)[:200]})
        for field, key in GTA_FACT_KEYS.items():
            fact = model.get(field)
            if not isinstance(fact, dict) or fact.get("value") is None:
                continue
            source = fact.get("source")
            if source not in GTA_FACT_SOURCES or isinstance(fact["value"], (list, dict, float)):
                continue
            facts.append(
                _fact(
                    route_id,
                    model_id,
                    key,
                    value=fact["value"],
                    source=str(source),
                    observed_at=observed_at,
                    evidence=f"gta: {field}",
                )
            )
    return models, facts


def _fact(  # noqa: PLR0913 - the fields of one fact
    route_id: str,
    model_id: str | None,
    key: str,
    *,
    value: JsonValue,
    source: str,
    observed_at: str,
    evidence: str,
) -> dict[str, JsonValue]:
    return {
        "subject": {"route_kind": "api_key", "route_id": route_id, "model_id": model_id},
        "key": key,
        "value": value,
        "source": source,
        "observed_at": observed_at,
        "evidence": evidence,
    }
