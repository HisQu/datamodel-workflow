"""A tool version waiting for its PC owner, answered in the web app: feature
`tool_approvals/1` (connector.md TA-6, 29 Oct; built provisionally, awaiting acceptance).

The connector owns the waiting request. It reports it with every `turn.rejected` it sends
for the turn (`tool_consent_required`), so the server shows it in the Thread and keeps no
approval state of its own. When the PC owner answers in the web app, the server relays the
answer with `tool_approval.answer`. The connector records it only for its own paired account,
for that exact request (its ID, the tool version and the turn's input digest), once, before
it expires, and only while its owner allows answers from the web app. It replies with
`tool_approval.answered`. The PC's own page and terminal still answer; the first answer wins.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Final

from pydantic import Field, StringConstraints

from dmw.kernel.json_forms.rfc8785 import JcsDigest
from dmw.threads.protocol.tool_turns import (
    ToolRunLimits,
    ToolRuntimeKind,
    ToolValueName,
    VersionReference,
)
from dmw.threads.protocol.values import ProtocolModel, Timestamp, UuidV7

TOOL_APPROVALS_FEATURE: Final = "tool_approvals/1"


class ToolModelUseShown(StrEnum):
    """What a tool version uses a model for, as its owner is told."""

    NONE = "none"
    LOCAL_EMBEDDING = "local_embedding"
    API_EMBEDDING = "api_embedding"


class ToolApprovalSdk(ProtocolModel):
    """The tool SDK a request also asks about (`tool_runs/2`): the server sends it with every
    run, and the PC owner approves each version once, as a tool version (the tool-agnostic
    connector's design, T-1 (a))."""

    version: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    digest: JcsDigest
    """The SDK's identity, computed by the connector from its files."""
    files: list[str]
    """Its file names in the run folder."""


class ToolApprovalDetails(ProtocolModel):
    """What the PC owner sees about a tool version before answering, the same on the PC's
    own page and in the web app: names, versions and declared facts, no code and no paths
    outside the workspace files the step names."""

    tool_ref: VersionReference
    tool_name: ToolValueName
    description: str | None
    """What the tool does, in its own header's words."""
    runtime: ToolRuntimeKind
    requires_python: str | None
    dependencies: list[str]
    """A Python tool's pinned dependencies; Node tools use built-in modules only."""
    author: str | None
    """Who opened the change set that merged the version; `None` when not known."""
    reviewers: list[str]
    provenance_known: bool
    model_use: ToolModelUseShown
    model: str | None
    """`<id>@<revision>` of an embedding model."""
    limits: ToolRunLimits | None
    """`None`: the header names none, so the server's defaults apply."""
    input_kinds: list[str]
    workspace_files: list[str]
    """Workspace files the step gives it, by the path the participant named."""
    reads_sources: bool
    """Whether it reads the project's source documents through the server."""
    sdk: ToolApprovalSdk | None = Field(default=None, exclude_if=lambda value: value is None)
    """The tool SDK this request also asks about; absent when the PC owner approved it
    already, and from connectors before `tool_runs/2`."""


class WebAppAnswers(StrEnum):
    """Whether the PC's owner lets the web app answer for this PC (`[tool_consent]
    web_app_answers`)."""

    ACCEPTED = "accepted"
    OFF = "off"
    """Only the PC's own page and its terminal answer."""


class PendingToolApproval(ProtocolModel):
    """The request a tool turn waits on, as the connector holds it."""

    request_id: UuidV7
    """Made by the connector; it stays while the tool version waits."""
    input_digest: JcsDigest
    """The turn's `input_digest`: the tool's code and this run's inputs."""
    expires_at: Timestamp
    """After this, the connector takes no answer relayed for this turn; each attempt renews it."""
    web_app_answers: WebAppAnswers
    tool: ToolApprovalDetails


class ToolApprovalChoice(StrEnum):
    APPROVED = "approved"
    DENIED = "denied"
    """Declined: the version stays declined on that PC until its owner asks again."""


class ToolApprovalAnswer(ProtocolModel):
    """The PC owner's answer in the web app to one waiting request."""

    request_id: UuidV7
    turn_id: UuidV7
    tool_ref: VersionReference
    input_digest: JcsDigest
    answer: ToolApprovalChoice
    answered_by: UuidV7
    """The signed-in account that answered; the connector takes only its own paired one."""


class ToolApprovalOutcome(StrEnum):
    """What came of a `tool_approval.answer`, as the connector reports it."""

    RECORDED = "recorded"
    """Recorded as the owner's answer for the tool version, given in the web app."""
    NOT_PENDING = "not_pending"
    """No such request waits: it was answered already, here or on the PC, or never matched."""
    EXPIRED = "expired"
    """The turn has not asked again within the request's lifetime."""
    OFF = "off"
    """The PC's owner lets only the PC's own page and terminal answer."""
    NOT_OWNER = "not_owner"
    """The answer is not from the account the connector is paired with."""


class ToolApprovalAnswered(ProtocolModel):
    outcome: ToolApprovalOutcome
