"""Positive field allowlists for connections, runner pairing and model discovery."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import PlainSerializer, BaseModel

from ..connections.models import ConnectionMetadata
from ..generation.context import CompletionSelection


type ResponseTimestamp = Annotated[
    datetime, PlainSerializer(lambda value: value.isoformat(), return_type=str)
]


class ConnectionPage(BaseModel):
    items: list[ConnectionMetadata]
    next_cursor: str | None


class ConnectionTestResult(BaseModel):
    status: Literal["available", "unavailable"]
    model_count: int | None
    checked_at: ResponseTimestamp


class RunnerPairing(BaseModel):
    code: str
    expires_at: ResponseTimestamp


class RunnerCredential(BaseModel):
    device_id: str
    credential: str
    status: Literal["pending_confirmation"]
    confirmation_challenge: str
    confirmation_expires_at: ResponseTimestamp


class RunnerPairingStatus(BaseModel):
    device_id: str
    status: Literal["pending_confirmation", "active", "revoked"]


class RunnerModel(BaseModel):
    id: str
    label: str


class RunnerProvider(BaseModel):
    provider: str
    installed: bool
    auth_state: str
    auth_mode: str = "unknown"
    cli_version: str | None = None
    capability_state: str = "unverified"
    reason_code: str = "capability_unverified"
    models: list[RunnerModel]
    ready: bool


class RunnerView(BaseModel):
    id: str
    label: str
    status: Literal["pending_confirmation", "active", "revoked"]
    online: bool
    ready: bool
    created_at: ResponseTimestamp
    last_seen_at: ResponseTimestamp | None
    revoked_at: ResponseTimestamp | None
    confirmation_expires_at: ResponseTimestamp | None = None
    reported_providers: list[RunnerProvider]


class RunnerPage(BaseModel):
    items: list[RunnerView]
    next_cursor: str | None


class ModelCapability(BaseModel):
    input_name: str
    display_name: str
    provider: str
    provider_model_id: str
    context_window_tokens: int | None
    max_output_tokens: int | None
    supports_tools: bool | None
    capability_source: str
    is_available: bool
    selection: CompletionSelection | None = None
    connection_id: str
    connection_label: str
    connection_mode: Literal["local"] | None = None


class ModelProviderStatus(BaseModel):
    status: str
    error: str | None = None


class ModelCatalogue(BaseModel):
    success: bool
    use_case: str
    default_model: str | None
    default_provider: str | None
    models: list[ModelCapability]
    provider_status: dict[str, ModelProviderStatus]
    connection_status: dict[str, ModelProviderStatus]
