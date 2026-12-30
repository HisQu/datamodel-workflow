"""Entry payloads about tool turns: the frozen request and the result (processes.md P-1,
P-6, P-7).

A tool turn is a turn: the same record, state machine, journal and at-most-once rule as an
agent turn (threads.md T-11). Its request and result have their own shapes, because a
tool turn has no prompt, agent, session or DMW tools: it runs one pinned tool version on
frozen input values. Each output is a `step_output` entry whose part is the output's name;
a proposal is a `step_output` with part `result` holding the change set.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, JsonValue, StringConstraints, model_validator

from dmw.content.public.process import ValueKind
from dmw.kernel.json_forms import JcsDigest
from dmw.threads.domain.turn_entries import RecordedProblem, ToolCallLine
from dmw.threads.domain.values import (
    CollectionVersionRefText,
    ConnectorIdText,
    EntryNumber,
    KeyName,
    LocalName,
    StepKey,
    ThreadsModel,
    TurnIdText,
    UserIdText,
    VersionRefText,
)
from dmw.threads.protocol.tool_turns import (
    ToolModelIdentity,
    ToolModelUse,
    ToolRunLimits,
    ToolRuntimeRoute,
    ToolValue,
)
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome, TurnUsage

Sha256Text = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
ToolText = Annotated[str, StringConstraints(min_length=1, max_length=200)]
"""A tool `VersionRef`, or `builtin:<name>@<version>`."""


class BuiltinToolRoute(ThreadsModel):
    """Run a built-in tool on the server, inside the module that owns the data (P-3)."""

    kind: Literal["built_in"]


type ToolTurnRoute = Annotated[ToolRuntimeRoute | BuiltinToolRoute, Field(discriminator="kind")]


class ToolInputUse(ThreadsModel):
    """How one tool input was filled: by which selector or input slot, reading what."""

    input: KeyName
    source: Literal["selector", "input"]
    selector_kind: str | None
    selector_version: int | None
    references_read: tuple[str, ...]
    """Every `VersionRef`, `SegmentRef` or `CollectionVersionRef` the value came from."""
    input_entry: EntryNumber | None
    """The `step_output` or other entry an input slot was bound to."""

    @property
    def given_by_the_step(self) -> bool:
        """The step's own selector gave the value, as its reviewed definition says; else a
        person, a tool or an earlier step named it."""
        return self.source == "selector"


class ToolVersionsUsed(ThreadsModel):
    """Every exact version a tool turn's input was built from (invariant 2, NFR-16)."""

    workflow: VersionRefText | None
    step: VersionRefText | None
    """`None` for a run of a tool without a step (`ToolTurnRequestedPayload`)."""
    tool: ToolText
    content_version: CollectionVersionRefText
    corpus_version: CollectionVersionRefText | None
    subject: str | None
    inputs: tuple[ToolInputUse, ...]
    server_version: str
    source_version: CollectionVersionRefText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """The Thread's bound source commit, when a tool input read it."""


class ToolRunPlan(ThreadsModel):
    """The frozen input of a tool run: references and small values (P-6). The tool file
    itself is read from the content repository by its reference when the turn is sent."""

    tool: ToolText
    tool_name: KeyName
    model_use: ToolModelUse
    model: ToolModelIdentity | None = Field(default=None, exclude_if=lambda value: value is None)
    """An embedding tool's model, from its reviewed header; part of `run_digest`."""
    parameters: dict[KeyName, JsonValue]
    """Every declared parameter, defaults filled in."""
    inputs: dict[KeyName, ToolValue]
    outputs: dict[KeyName, ValueKind]
    limits: ToolRunLimits | None
    """`None` for a built-in tool."""
    run_digest: JcsDigest


class ToolTurnRequestedPayload(ThreadsModel):
    """The frozen tool turn: a tool step of the Workflow or ad hoc, or a tool version run
    without a step (W2-6). Without a step it is a participant's run of a tool, which is the
    Thread's open turn like any other, or the agent's `run_tool` call, which runs inside
    the agent turn named by `called_in` and leaves the open turn alone."""

    kind: Literal["tool_turn_requested"]
    turn_id: TurnIdText
    step_key: StepKey | None
    """`None` for a run without a step."""
    step: VersionRefText | None
    based_on_entry: EntryNumber
    route: ToolTurnRoute
    permission_profile: LocalName | None
    """The host's profile for item tools; `None` for a built-in tool."""
    run: ToolRunPlan
    versions_used: ToolVersionsUsed
    proposes: KeyName | None
    """The output the step proposes as a change set when the run completes."""
    requested_by: UserIdText | None
    supersedes: EntryNumber | None = Field(default=None, exclude_if=lambda value: value is None)
    """A rerun's withdrawal of the waiting human step request after its step: that request
    showed an older output (RF-03). One entry with the rerun, so neither takes effect
    alone; absent for other requests."""
    called_in: TurnIdText | None = Field(default=None, exclude_if=lambda value: value is None)
    """The agent turn whose `run_tool` call asked for this run; absent otherwise."""

    @property
    def runs_on_server(self) -> bool:
        """A built-in tool's run: the server runs it, no PC (P-3); its turn record and the
        folded path both say so from here."""
        return isinstance(self.route, BuiltinToolRoute)

    @model_validator(mode="after")
    def _step_or_none(self) -> Self:
        if (self.step_key is None) != (self.step is None):
            message = "A tool turn names both its step key and its step, or neither."
            raise ValueError(message)
        if self.proposes is not None and self.step is None:
            message = "Only a tool step proposes: a run without a step proposes nothing."
            raise ValueError(message)
        if self.called_in is not None and self.step is not None:
            message = "An agent's run of a tool has no step."
            raise ValueError(message)
        return self


class ToolRuntimeUsed(ThreadsModel):
    runtime: Literal["node", "python", "built_in"]
    version: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    """The runtime's version, or DMW's server version for a built-in tool."""
    sdk_version: Annotated[str, StringConstraints(min_length=1, max_length=200)] | None
    sdk_digest: JcsDigest | None = Field(default=None, exclude_if=lambda value: value is None)
    """The SDK the connector staged, by the identity the PC owner approved (`tool_runs/2`);
    absent before it and for built-in tools."""
    environment_digest: Sha256Text | None = None
    """A Python tool's installed environment: `sha256:` of its lock file."""
    model: ToolModelIdentity | None = Field(default=None, exclude_if=lambda value: value is None)
    """The local model the connector handed an embedding tool: its checkpoint was in the
    PC's model folder at admission (vector-search.md V-4)."""


class ToolInputFile(ThreadsModel):
    """A file in the host's workspace that a run read for a `workspace_file` input. The
    file stays on the host's PC; its digest is what the result rests on."""

    path: Annotated[str, StringConstraints(min_length=1, max_length=1000)]
    sha256: Sha256Text
    size_bytes: Annotated[int, Field(ge=0)]


class ToolRunOutcome(ThreadsModel):
    """What a run gave, from the connector or from a built-in tool, checked against the
    tool's declaration. Kept on the turn's record, in the write that decides which result
    counts, before any entry is written from it (ADR-0026, option A)."""

    outcome: TurnOutcome
    outputs: dict[str, ToolValue]
    """Empty unless the run completed with the declared outputs."""
    runtime: ToolRuntimeUsed | None
    memoized: bool
    usage: TurnUsage
    provider_contact: ProviderContact
    problem: RecordedProblem | None
    connector_id: str | None
    started_at: str | None
    finished_at: str | None
    reported_by: Literal["connector", "server"]
    input_files: dict[str, ToolInputFile]


class ToolTurnFinishedPayload(ThreadsModel):
    """The result of a tool turn, appended once (key `turn-finished:<turn id>`)."""

    kind: Literal["tool_turn_finished"]
    turn_id: TurnIdText
    request_entry: EntryNumber
    outcome: TurnOutcome
    output_entries: tuple[EntryNumber, ...]
    """The `step_output` entries of this run, one per output, then the proposal."""
    runtime: ToolRuntimeUsed | None
    """`None` when nothing ran."""
    memoized: bool
    usage: TurnUsage
    provider_contact: ProviderContact
    problem: RecordedProblem | None
    connector_id: ConnectorIdText | None
    started_at: str | None
    finished_at: str | None
    reported_by: Literal["connector", "server"]
    summary: ToolCallLine | None = None
    """The built-in tool's own line, in each UI language; old recordings may omit it."""
    input_files: dict[KeyName, ToolInputFile] = Field(default_factory=dict)
    """Per `workspace_file` input, the file the connector read for it."""
