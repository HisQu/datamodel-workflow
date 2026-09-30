"""Shared pure request estimates for execution and durable transport reservations."""
from __future__ import annotations
import json
from gta.completion import Message, ToolDefinition, estimate_tokens

def estimated_request_tokens(
    messages: tuple[Message, ...], definitions: tuple[ToolDefinition, ...] = (),
) -> int:
    """Estimate the same initial prompt and tool definition envelope used by run_stage."""
    definitions_message = (
        Message(role="system", content=json.dumps(
            [definition.to_dict() for definition in definitions],
            ensure_ascii=False, sort_keys=True,
        )) if definitions else None
    )
    budget_messages = (*messages, definitions_message) if definitions_message else messages
    return estimate_tokens(budget_messages).tokens


def reserved_request_tokens(
    messages: tuple[Message, ...], definitions: tuple[ToolDefinition, ...],
    max_output_tokens: int | None,
) -> int:
    """One provider reservation, shared by live execution and checkpoint audit."""
    return estimated_request_tokens(messages, definitions) + (max_output_tokens or 0)
