"""Explicit versioned followup messages for bounded executor fixtures."""

from gta.completion import Message

from datamodel_workflow.generation.prompts import (
    bundled_cq_prompt,
    parse_prompt_set,
    render_followup_messages,
)

FINISH_MESSAGES = tuple(
    Message(role=role, content=content)
    for role, content in render_followup_messages(
        parse_prompt_set(bundled_cq_prompt()).stages[0].finish
    )
)
