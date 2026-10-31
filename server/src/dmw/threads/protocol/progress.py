"""What a running turn reports on the wire: `turn.progress` events, lossy and rate-limited
(connector-protocol.md, Messages; threads.md T-15). The live hub relays them to browsers."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from dmw.threads.protocol.values import ProtocolModel

ToolCallIdentifier = Annotated[str, StringConstraints(min_length=1, max_length=200)]
"""The agent's ID of one of its tool calls."""


class ToolKind(StrEnum):
    """ACP's tool kinds."""

    READ = "read"
    EDIT = "edit"
    DELETE = "delete"
    MOVE = "move"
    SEARCH = "search"
    EXECUTE = "execute"
    THINK = "think"
    FETCH = "fetch"
    SWITCH_MODE = "switch_mode"
    OTHER = "other"


class ToolCallStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class PlanEntryPriority(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class PlanEntryStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class MessageDeltaEvent(ProtocolModel):
    kind: Literal["message_delta"]
    message_index: Annotated[int, Field(ge=0)]
    text: str


class ToolCallEvent(ProtocolModel):
    kind: Literal["tool_call"]
    tool_call_id: ToolCallIdentifier
    title: str
    tool_kind: ToolKind
    status: ToolCallStatus


class PlanEntry(ProtocolModel):
    content: str
    priority: PlanEntryPriority
    status: PlanEntryStatus


class PlanEvent(ProtocolModel):
    kind: Literal["plan"]
    entries: list[PlanEntry]


class WorkProgressEvent(ProtocolModel):
    """A tool's own count of its work so far, such as documents converted of all (F67): what
    a step's progress bar shows. The connector reads it about once a second."""

    kind: Literal["work_progress"]
    done: Annotated[int, Field(ge=0)]
    total: Annotated[int, Field(ge=1)]


class ModelDownloadEvent(ProtocolModel):
    """The bytes of the local model a tool names received so far, fetched once per PC before the
    tool's time starts (vector-search.md V-4): what the step shows while the model comes. Sent
    only where both sides list `tool_model_provisioning/1`."""

    kind: Literal["model_download"]
    received_bytes: Annotated[int, Field(ge=0)]
    finished: bool
    """The model is on the PC and the tool starts: the step no longer says it downloads."""


ProgressEvent = Annotated[
    MessageDeltaEvent | ToolCallEvent | PlanEvent | WorkProgressEvent | ModelDownloadEvent,
    Field(discriminator="kind"),
]
