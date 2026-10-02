"""GTA transport and estimation adapter for the single generation loop."""

from __future__ import annotations
from collections.abc import Awaitable, Callable
import json
from gta.completion import (
    CompletionService,
    Credentials,
    Message as GTAMessage,
    CompletionRequest as GTARequest,
    connection_capabilities,
    estimate_tokens as gta_estimate_tokens,
)
from gta.completion.errors import RateLimitedError
from datamodel_workflow.core.completion import (
    CompletionRequest,
    CompletionResponse,
    Message,
    ToolDefinition,
)
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.runtime.completion_config import SYNTHETIC_COMPLETIONS
from datamodel_workflow.generation.execution import ProviderExecution as Execution
from datamodel_workflow.generation.provider import ProviderRateLimited
from datamodel_workflow.generation.token_accounting import (
    estimated_request_tokens as estimate_request,
)


def estimate_tokens(messages: tuple[Message, ...]) -> int:
    return gta_estimate_tokens(
        tuple(
            GTAMessage.model_validate_json(message.model_dump_json())
            for message in messages
        )
    ).tokens


def estimated_request_tokens(
    messages: tuple[Message, ...], definitions: tuple[ToolDefinition, ...] = ()
) -> int:
    return estimate_request(messages, definitions, estimator=estimate_tokens)


def validate_selection(selection: CompletionSelection) -> None:
    synthetic = SYNTHETIC_COMPLETIONS.get(selection.provider)
    if synthetic is not None:
        if (selection.model, selection.connection_id, selection.connection_mode) != (
            synthetic.model,
            synthetic.connection_id,
            "api",
        ):
            raise InvalidRequest(
                "synthetic mode requires its configured connection",
                code="generation.synthetic_selection_invalid",
            )
    elif selection.model in {value.model for value in SYNTHETIC_COMPLETIONS.values()}:
        raise InvalidRequest(
            "synthetic mode requires its configured provider",
            code="generation.synthetic_selection_invalid",
        )
    capabilities = connection_capabilities(
        selection.provider, selection.connection_mode
    )
    if selection.connection_mode == "local" and (
        not capabilities.supported or selection.connection_id == "installation"
    ):
        raise InvalidRequest(
            "local mode requires a supported provider and exact device ID",
            code="generation.local_selection_invalid",
        )
    if (
        selection.provider_session_retention is not None
        and not capabilities.supports_retained_sessions
    ):
        raise InvalidRequest(
            "selected connection does not support retained provider sessions",
            code="generation.session_retention_unsupported",
        )


class GTAProvider:
    def __init__(
        self, service: CompletionService, credentials: Credentials | None = None
    ):
        self.service, self.credentials = service, credentials

    async def __aexit__(self, *args: object) -> None:
        await self.service.__aexit__(*args)

    def estimate_tokens(self, messages: tuple[Message, ...]) -> int:
        return estimate_tokens(messages)

    def validate_request(self, request: CompletionRequest) -> None:
        capabilities = connection_capabilities(
            request.provider,
            SYNTHETIC_COMPLETIONS[request.provider].connection_mode
            if request.provider in SYNTHETIC_COMPLETIONS
            else request.connection_mode,
        )
        if (
            request.max_output_tokens is not None
            and capabilities.supports_max_output_tokens is False
        ):
            raise InvalidRequest(
                "Selected completion connection cannot enforce the requested output cap.",
                code="generation.output_cap_unsupported",
            )
        if (
            request.temperature is not None
            and capabilities.supports_temperature is False
        ):
            raise InvalidRequest(
                "selected completion connection does not support temperature",
                code="generation.temperature_unsupported",
            )

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        data = request.model_dump(mode="json")
        synthetic = SYNTHETIC_COMPLETIONS.get(request.provider)
        if synthetic is not None:
            data["connection_mode"] = synthetic.connection_mode
        self.validate_request(request)
        try:
            response = await self.service.complete(
                GTARequest.model_validate_json(json.dumps(data)),
                credentials=self.credentials,
            )
        except RateLimitedError as error:
            raise ProviderRateLimited(str(error)) from error
        return CompletionResponse.model_validate_json(
            json.dumps(
                {
                    key: value
                    for key, value in response.model_dump(mode="json").items()
                    if key in CompletionResponse.model_fields
                }
            )
        )


def build_provider_execution(
    service: CompletionService | None,
    credentials: Credentials | None = None,
    before_sensitive_use: Callable[[], Awaitable[None]] | None = None,
) -> Execution:
    return Execution(
        GTAProvider(service, credentials) if service else None, before_sensitive_use
    )
