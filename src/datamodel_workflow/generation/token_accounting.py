"""Shared pure request estimates for execution and durable transport reservations."""

from __future__ import annotations
import json
from datamodel_workflow.core.completion import Message, ToolDefinition
from .provider import TokenEstimator
from datamodel_workflow.core.usage import output_reservation_tokens


def estimated_request_tokens(
    messages: tuple[Message, ...],
    definitions: tuple[ToolDefinition, ...] = (),
    *,
    estimator: TokenEstimator,
) -> int:
    """Estimate the same initial prompt and tool definition envelope used by run_stage."""
    definitions_message = (
        Message(
            role="system",
            content=json.dumps(
                [definition.model_dump(mode="json") for definition in definitions],
                ensure_ascii=False,
                sort_keys=True,
            ),
        )
        if definitions
        else None
    )
    budget_messages = (
        (*messages, definitions_message) if definitions_message else messages
    )
    return estimator(budget_messages)


def reserved_request_tokens(
    messages: tuple[Message, ...],
    definitions: tuple[ToolDefinition, ...],
    max_output_tokens: int | None,
    *,
    estimated_output_tokens: int | None = None,
    estimator: TokenEstimator,
) -> int:
    """One provider reservation, shared by live execution and checkpoint audit."""
    return estimated_request_tokens(
        messages, definitions, estimator=estimator
    ) + output_reservation_tokens(max_output_tokens, estimated_output_tokens)
