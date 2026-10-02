"""Explicit followup messages for bounded executor fixtures."""

from datamodel_workflow.core.completion import Message

FINISH_MESSAGES = (
    Message(
        role="user",
        content="No further tool requests. Finish now with the available evidence; "
        "report gaps explicitly.",
    ),
)
