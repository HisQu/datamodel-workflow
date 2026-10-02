"""Application-owned recorded provider exchange values."""

from __future__ import annotations
from typing import Literal
from pydantic import Field, JsonValue, model_validator
from .models import FrozenModel

ConnectionMode = Literal["api", "local", "mock"]
Role = Literal["system", "developer", "user", "assistant", "tool"]
JsonObject = dict[str, JsonValue]


class ToolCall(FrozenModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    arguments: JsonObject = Field(default_factory=dict)


class ToolDefinition(FrozenModel):
    name: str = Field(min_length=1)
    description: str
    parameters: JsonObject


class SessionState(FrozenModel):
    """Versioned provider state, bound to one provider/model/mode identity.

    On a Message, this preserves native response fragments needed for replay.
    CompletionRequest.session instead carries an optional resume cursor.
    """

    version: int = Field(ge=1)
    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    connection_mode: ConnectionMode
    data: JsonObject


class Message(FrozenModel):
    role: Role
    content: str | None = None
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None
    provider_state: SessionState | None = None

    @model_validator(mode="after")
    def valid_message(self) -> Message:
        if self.tool_calls and self.role != "assistant":
            raise ValueError("Only assistant messages can contain tool calls")
        if self.role == "tool" and not self.tool_call_id:
            raise ValueError("Tool messages require tool_call_id")
        if self.role != "tool" and self.tool_call_id is not None:
            raise ValueError("Only tool messages can set tool_call_id")
        if self.provider_state is not None and self.role != "assistant":
            raise ValueError("Only assistant messages can contain provider state")
        if self.content is None and not self.tool_calls and self.provider_state is None:
            raise ValueError("A message needs content, tool calls or provider state")
        return self


class Usage(FrozenModel):
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    cached_input_tokens: int | None = Field(default=None, ge=0)


class RetainedSessionContext(FrozenModel):
    """Explicit provider retention for one caller-owned connection and stage."""

    retention: Literal["provider"] = "provider"
    connection_id: str = Field(min_length=1, max_length=120)
    scope: str = Field(min_length=1, max_length=160)


class CompletionRequest(FrozenModel):
    provider: str
    model: str
    messages: tuple[Message, ...]
    connection_mode: ConnectionMode = "api"
    tools: tuple[ToolDefinition, ...] = ()
    tool_mode: Literal["native", "emulated"] = "native"
    session: SessionState | None = None
    session_context: RetainedSessionContext | None = None
    max_output_tokens: int | None = None
    temperature: float | None = None


class SamplingSettings(FrozenModel):
    """Values the adapter reports sending; not proof of provider-effective sampling."""

    temperature: float | None = None
    top_p: float | None = None
    source: Literal["request", "model_default"]


class ClientFacts(FrozenModel):
    """Non-secret facts about the client that performed a call, as reported."""

    adapter_id: str = Field(min_length=1, max_length=200)
    gta_version: str | None = None
    gta_revision: str | None = None
    sdk_name: str | None = None
    sdk_version: str | None = None
    cli_name: str | None = None
    cli_version: str | None = None


class RunnerFacts(FrozenModel):
    """The authenticated Connect device and distribution observed at delivery."""

    device_id: str = Field(min_length=1)
    connect_version: str | None = Field(default=None, min_length=1, max_length=80)


class CompletionResponse(FrozenModel):
    message: Message
    usage: Usage = Field(default_factory=Usage)
    sampling: SamplingSettings | None = None
    session: SessionState | None = None
    provider_model: str | None = None
    request_id: str | None = None
    runtime_facts: ClientFacts | None = None
    runner: RunnerFacts | None = None


class CallRecord(FrozenModel):
    """What one provider call ran with, as observed; never read from configuration.

    The requested model is what DMW asked for; the provider model is what the
    provider reported. Values nobody reported stay None.
    """

    identity_schema: Literal[1] = 1
    provider: str = Field(min_length=1)
    connection_mode: ConnectionMode
    requested_model: str = Field(min_length=1)
    provider_model: str | None = None
    request_id: str | None = None
    max_output_tokens: int | None = None
    sampling: SamplingSettings | None = None
    client: ClientFacts | None = None
    runner: RunnerFacts | None = None

    @classmethod
    def observed(
        cls, request: CompletionRequest, response: CompletionResponse
    ) -> CallRecord:
        return cls(
            provider=request.provider,
            connection_mode=request.connection_mode,
            requested_model=request.model,
            provider_model=response.provider_model,
            request_id=response.request_id,
            max_output_tokens=request.max_output_tokens,
            sampling=response.sampling,
            client=response.runtime_facts,
            runner=response.runner,
        )
