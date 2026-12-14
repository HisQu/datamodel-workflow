"""Entry payloads about agent turns: the frozen request, tool calls, structured outputs and
the result (threads.md T-2, T-4, T-12; mcp-endpoint.md, What is recorded).

The wire parts of a turn (route, tools, limits, input blocks, usage, local tool calls)
are the connector protocol's own models, so the log holds exactly what was sent and
received, with no second definition.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import Field, JsonValue, StringConstraints, ValidationError

from dmw.content.public.process import AnnotationDestination, ValueKind
from dmw.kernel.checks import ClaimKind, is_explicit_claim
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import JcsDigest
from dmw.threads.domain.capability_basis import TurnCapabilityBasis
from dmw.threads.domain.values import (
    CollectionVersionRefText,
    ConnectorIdText,
    EntryNumber,
    KeyName,
    LocalName,
    SegmentRefText,
    StepKey,
    ThreadsModel,
    TurnIdText,
    UserIdText,
    VersionRefText,
)
from dmw.threads.protocol.draft_messages import StepDraft
from dmw.threads.protocol.turns import (
    AgentRan,
    AgentSessionRequest,
    AgentSetupKind,
    AgentSetupRecord,
    InputBlock,
    LocalToolCall,
    PermissionModeKind,
    ProviderContact,
    SessionUse,
    StopReason,
    TurnKind,
    TurnLimits,
    TurnOutcome,
    TurnRoute,
    TurnTools,
    TurnUsage,
)

if TYPE_CHECKING:
    from dmw.threads.protocol.values import Problem
    from dmw.threads.screening import SecretScreening

MAXIMUM_ANNOTATION_NOTE: Final = 2000
MAXIMUM_QUOTE: Final = 2000

TimeLimitStop = Literal["time_limit"]
"""The stop reason only the server records, never a connector: the turn's time limit ended
it and the step's last checked draft was handed in as its output (threads.md T-3b)."""


class RecordedProblem(ThreadsModel):
    """A problem as the log keeps it: the kernel's problem details without the request
    they first appeared in (NFR-5)."""

    code: str
    title: str
    status: int
    detail: str
    details: dict[str, JsonValue]

    @classmethod
    def of_reported(cls, problem: Problem, screening: SecretScreening) -> Self:
        """A problem a connector reported, the agent's own words in it redacted and bounded
        (D-4)."""
        return cls(
            code=problem.code,
            title=problem.title,
            status=problem.status,
            detail=problem.detail,
            details=problem.details,
        ).screened(screening)

    def screened(self, screening: SecretScreening) -> Self:
        """This problem as a Run may show it (D-4): the agent's words only in
        `details.agent_message`, redacted and bounded. Screening it again changes nothing."""
        detail = without_echoed_words(self.detail)
        details = screening.screen_agent_words(self.details)
        if detail == self.detail and details == self.details:
            return self
        return self.model_copy(update={"detail": detail, "details": details})

    @classmethod
    def of(cls, error: DmwError) -> Self:
        return cls(
            code=error.code.identifier,
            title=error.code.title,
            status=error.code.http_status.value,
            detail=error.message,
            details=dict(error.details),
        )

    def error(self, unknown: ErrorCode) -> DmwError:
        """The problem as the kernel's error again; `unknown` for a code this server does
        not know."""
        return DmwError(
            ErrorCode.of_identifier(self.code) or unknown, self.detail, details=self.details
        )


_ECHOED_WORDS: Final = re.compile(r' The agent said: ".*"', re.DOTALL)


def without_echoed_words(detail: str) -> str:
    """`detail` without the agent's words that connectors of 21 Oct to 15 Nov copied into it
    unscreened (` The agent said: "…"`, at its end or before the remedy, which has no
    quotes); the words themselves stay in `details.agent_message`, screened."""
    return _ECHOED_WORDS.sub("", detail)


class OutputKind(StrEnum):
    TEXT = "text"
    ANNOTATIONS = "annotations"
    INSTANCE_DATA = "instance_data"
    CHANGE_SET = "change_set"


class ExpectedOutput(ThreadsModel):
    """What the turn's step must submit, resolved at preparation, so the MCP endpoint
    checks submissions against exact versions."""

    kind: OutputKind
    required: bool
    label_list: VersionRefText | None
    """For annotations: the label list version the step's placeholder resolved to."""
    document: VersionRefText | None
    """For annotations: the subject document they anchor to."""
    allowed_item_kinds: tuple[KeyName, ...]
    """For change sets, and for `reply` turns: item kinds `propose_change_set` may touch."""
    destination: AnnotationDestination | None = None
    """For annotations: content change set, knowledge data (Q-43) or the Thread log (G2).
    `None` in turns requested before the field existed, which went to knowledge data."""


class PlaceholderUse(ThreadsModel):
    """How one placeholder was filled: by which selector or input, reading what."""

    placeholder: KeyName
    source: Literal["selector", "input"]
    selector_kind: str | None
    selector_version: int | None
    references_read: tuple[str, ...]
    """Every `VersionRef`, `SegmentRef` or `CollectionVersionRef` the text came from."""
    input_entry: EntryNumber | None
    reduction_level: int
    """How far compaction reduced it; 0 is unreduced."""


class CompactionReport(ThreadsModel):
    method: KeyName
    version: Annotated[int, Field(ge=1)]
    estimated_tokens_before: int
    estimated_tokens_after: int
    reductions: dict[KeyName, int]
    """Placeholder → reduction level applied."""


class StepPlacement(ThreadsModel):
    """Where a step of the Thread's Workflow is placed: the Workflow version that places it
    itself (a sub-workflow's, inside one) and its key there (module B's flattened plan)."""

    workflow: VersionRefText
    key: KeyName


class VersionsUsed(ThreadsModel):
    """Every exact version a turn's input was built from (invariant 6, NFR-16)."""

    workflow: VersionRefText | None
    step: VersionRefText | None
    prompt: VersionRefText | None
    content_version: CollectionVersionRefText
    corpus_version: CollectionVersionRefText | None
    subject: str | None
    selection: tuple[str, ...] = Field(default=(), exclude_if=lambda value: not value)
    placeholders: tuple[PlaceholderUse, ...]
    input_entries: tuple[EntryNumber, ...]
    agent_instructions: VersionRefText | None
    """The run's agent instructions that opened the agent's conversation: set where the turn
    started one, fresh or isolated (F-4; isolated ones before it opened without)."""
    step_instructions: VersionRefText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """The step's own agent instructions this turn sent as their own block (WD-1+3 D-2); left
    out when none, as in every turn recorded before them."""
    history_preamble: str | None
    """The preamble method, for fresh sessions."""
    compaction: CompactionReport | None
    server_version: str
    placement: StepPlacement | None = Field(default=None, exclude_if=lambda value: value is None)
    """The step's placement, for a step's turn; `None` for a reply and in turns recorded
    before it (W-13)."""


class TurnSkill(ThreadsModel):
    """A skill the step offers or requests in this turn (processes.md P-9); the MCP
    endpoint's `list_skills` and `read_skill` serve exactly these."""

    skill: VersionRefText
    name: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    description: Annotated[str, StringConstraints(min_length=1, max_length=1024)]
    use: Literal["offered", "requested"]


class TurnRequestedPayload(ThreadsModel):
    """The frozen turn (T-4): the connector receives exactly this input."""

    kind: Literal["turn_requested"]
    turn_id: TurnIdText
    turn_kind: TurnKind
    step_key: StepKey | None
    step: VersionRefText | None
    covers: tuple[EntryNumber, ...]
    """Message entries this turn hands over."""
    based_on_entry: EntryNumber
    input: tuple[InputBlock, ...]
    input_digest: JcsDigest
    versions_used: VersionsUsed
    route: TurnRoute
    permission_profile: LocalName
    tools: TurnTools
    session: AgentSessionRequest
    limits: TurnLimits
    expected_output: ExpectedOutput
    requested_by: UserIdText | None
    """The participant who asked for it, or `None` for the runner."""
    skills: tuple[TurnSkill, ...] = ()
    """The step's skills, pinned; empty for replies and turns before skills existed."""
    next_route: TurnRoute | None = None
    """The allowed route after this one, named if this one's credit runs out (Q-93)."""
    capabilities: TurnCapabilityBasis | None = None
    """What the route was matched on (CAP-3); `None` in turns before capability facts."""
    agent_setup: AgentSetupKind = AgentSetupKind.EXTEND
    """`dmw_only` when the turn must not use the host's own agent setup (AP-6)."""
    permission_mode: PermissionModeKind = Field(
        default=PermissionModeKind.AUTO_REVIEW,
        exclude_if=lambda value: value is PermissionModeKind.AUTO_REVIEW,
    )
    """The Run's permission mode when the turn was asked for (TA-3); requests stored before it
    read as Auto."""
    supersedes: EntryNumber | None = Field(default=None, exclude_if=lambda value: value is None)
    """A rerun's withdrawal of the waiting human step request after its step: that request
    showed an older output (RF-03). One entry with the rerun, so neither takes effect
    alone; absent for other requests."""
    input_values: dict[KeyName, JsonValue] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )
    """This run's values for the step's declared inputs (ADR-0032 D7), frozen with the
    turn; each is rendered into the prompt block, so `input_digest` covers it. Absent when
    there are none, so earlier turns keep their bytes."""
    item_tools: tuple[VersionRefText, ...] = Field(default=(), exclude_if=lambda value: not value)
    """The tool versions the agent may run through `run_tool` in this turn (W2-6): its
    step's `tools.item_tools`, the tools its skills bundle, and the tools the messages it
    answers give it. The turn note names them, so `input_digest` covers them. Absent when
    there are none, so earlier turns keep their bytes."""
    talk: TalkUse | None = Field(default=None, exclude_if=lambda value: value is None)
    """A person's talk with the agent of a reviewed step (F105): this turn is a run of that
    agent step, in its own session. Absent for every other turn."""
    draft: StepDraft | None = Field(default=None, exclude_if=lambda value: value is None)
    """The step's draft file on the host's PC (threads.md T-3b): a step turn whose output is
    instance data. Absent for every other turn, so earlier turns keep their bytes."""


class ToolCallLine(ThreadsModel):
    """A tool call in one plain line, what it did and what came back, in each UI language."""

    en: Annotated[str, StringConstraints(min_length=1, max_length=300)]
    de: Annotated[str, StringConstraints(min_length=1, max_length=300)]


class ToolCallPayload(ThreadsModel):
    """One DMW tool call by the agent (mcp-endpoint.md, What is recorded). No item content
    or annotation lists: those are in Git or in the `step_output` entry."""

    kind: Literal["tool_call"]
    turn_id: TurnIdText
    tool: KeyName
    arguments: dict[str, JsonValue]
    outcome: str
    """`ok`, or the problem code."""
    result_summary: dict[str, JsonValue]
    references_read: tuple[str, ...]
    started_at: str
    duration_milliseconds: int
    summary: ToolCallLine | None = Field(default=None, exclude_if=lambda value: value is None)
    """The tool's own line for a call that succeeded; absent on failures and older entries."""


class Annotation(ThreadsModel):
    """One anchored annotation: half-open code-point offsets into the document text."""

    segment: SegmentRefText
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(ge=1)]
    quote: Annotated[str, StringConstraints(min_length=1, max_length=MAXIMUM_QUOTE)]
    label: KeyName
    note: Annotated[str, StringConstraints(max_length=MAXIMUM_ANNOTATION_NOTE)]


class AnnotationSet(ThreadsModel):
    """Annotations of one document version against one label list version (W-6)."""

    output_kind: Literal["annotations"]
    document: VersionRefText
    documents: tuple[VersionRefText, ...] = Field(default=(), exclude_if=lambda value: not value)
    """Anchored documents; empty means the navigation document alone (W-15)."""
    label_list: VersionRefText
    annotations: tuple[Annotation, ...]

    @classmethod
    def stored(cls, value: JsonValue) -> AnnotationSet:
        """The set as an `annotations` value or a `dmw-annotation-set/1` artifact holds it,
        without `output_kind`; `OUTPUT_INVALID` if it is no annotation set."""
        if not isinstance(value, dict):
            raise _not_an_annotation_set()
        try:
            return cls.model_validate({**value, "output_kind": "annotations"})
        except ValidationError as error:
            raise _not_an_annotation_set() from error


def _not_an_annotation_set() -> DmwError:
    return DmwError(ErrorCode.OUTPUT_INVALID, "The value is no annotation set.")


class InstanceEvidence(ThreadsModel):
    """The exact span that says a statement: half-open code-point offsets, as for annotations."""

    segment: SegmentRefText
    start: Annotated[int, Field(ge=0)]
    end: Annotated[int, Field(ge=1)]
    quote: Annotated[str, StringConstraints(min_length=1, max_length=MAXIMUM_QUOTE)]


class InstanceStatement(ThreadsModel):
    """One statement of instance data: the triples the agent wrote (canonical N-Triples
    lines, individuals as `urn:dmw:entity:<local name>`), the spans that say them, and a
    note. A statement without evidence cannot be recorded (K-9)."""

    triples: Annotated[tuple[str, ...], Field(min_length=1)]
    evidence: Annotated[tuple[InstanceEvidence, ...], Field(min_length=1)]
    note: Annotated[str, StringConstraints(max_length=MAXIMUM_ANNOTATION_NOTE)]
    claim: ClaimKind = Field(default=ClaimKind.EXPLICIT, exclude_if=is_explicit_claim)
    """What it claims about the passage (R6); an interpretive statement is never accepted."""


class InstanceDataSet(ThreadsModel):
    """Instance data of one document version against one version of the project's model
    (K-9). The shapes of that version passed before it was recorded."""

    output_kind: Literal["instance_data"]
    document: VersionRefText
    documents: tuple[VersionRefText, ...] = Field(default=(), exclude_if=lambda value: not value)
    """Anchored documents; empty means the navigation document alone (W-15)."""
    model: CollectionVersionRefText
    statements: tuple[InstanceStatement, ...]

    @classmethod
    def stored(cls, value: JsonValue) -> InstanceDataSet:
        """The set as an `instance_data` value holds it, without `output_kind`: a step's output
        wired into a tool (`structured_value`) or an assembled vita (E4); `OUTPUT_INVALID` if
        it is no instance data."""
        if not isinstance(value, dict):
            raise _not_instance_data()
        try:
            return cls.model_validate({**value, "output_kind": "instance_data"})
        except ValidationError as error:
            raise _not_instance_data() from error


def _not_instance_data() -> DmwError:
    return DmwError(ErrorCode.OUTPUT_INVALID, "The value is no instance data.")


class ChangeSetResult(ThreadsModel):
    output_kind: Literal["change_set"]
    change_set_id: str
    head: str
    collection: Literal["project_content", "corpus"] = "project_content"
    """Whose change set: the project's content, or the Thread's corpus (a tool step's
    corpus import, Q-30), which is reviewed on its own page."""


class ToolValueOutput(ThreadsModel):
    """One output of a tool run, inline (processes.md P-7)."""

    output_kind: Literal["value"]
    value_kind: ValueKind
    value: JsonValue
    digest: JcsDigest
    """`sha256-jcs:` of `value` (its RFC 8785 form)."""


type StructuredOutput = Annotated[
    AnnotationSet | InstanceDataSet | ChangeSetResult | ToolValueOutput,
    Field(discriminator="output_kind"),
]


class TalkContinuation(StrEnum):
    """How a talk continues the reviewed step's agent session (F105)."""

    THREAD = "thread"
    """The step runs in the Thread's session, so the talk continues that one."""
    RESUMED = "resumed"
    """The agent is asked to resume its own closed session (`session.mode` `resume`)."""
    REBUILT = "rebuilt"
    """A new session gets the earlier exchange as text: the agent could not resume its own,
    or it ran where it cannot be resumed (another PC, an API-key route)."""


class TalkUse(ThreadsModel):
    """What a talk sends, and to which earlier turn (F105)."""

    talk_step: VersionRefText
    """The talk step the review offers, pinned: its prompt frames the follow-up."""
    review_entry: EntryNumber
    """The review step's request the talk answers instead of a confirmation."""
    earlier_request: EntryNumber
    """The agent turn whose output the review showed; the talk continues its session."""
    reviewed: StructuredOutput | None
    """The reviewer's edited result the changes were rendered from; `None` when they
    changed nothing."""
    request: str
    """What the person asks the agent to do."""
    continuation: TalkContinuation


class StepOutputPayload(ThreadsModel):
    """A valid structured submission; a later one in the same turn replaces it. An agent
    step's is part `result`; a tool step has one per output, named like the output, and
    `result` for the change set it proposed."""

    kind: Literal["step_output"]
    turn_id: TurnIdText
    part: KeyName
    output: StructuredOutput


class TurnFinishedPayload(ThreadsModel):
    """The result of a turn, appended once (key `turn-finished:<turn id>`)."""

    kind: Literal["turn_finished"]
    turn_id: TurnIdText
    request_entry: EntryNumber
    outcome: TurnOutcome
    stop_reason: StopReason | TimeLimitStop | None = Field(title="Recorded stop reason")
    agent_messages: tuple[str, ...]
    """Every agent message in order; the last is the answer."""
    local_tool_calls: tuple[LocalToolCall, ...]
    output_entry: EntryNumber | None
    """The turn's last `step_output`, if any."""
    usage: TurnUsage
    agent: AgentRan | None
    session_use: SessionUse | None
    agent_compacted_context: bool
    provider_contact: ProviderContact
    problem: RecordedProblem | None
    connector_id: ConnectorIdText | None
    permission_profile: LocalName
    started_at: str | None
    finished_at: str | None
    redacted_patterns: tuple[KeyName, ...]
    """Secret patterns that matched agent output and were replaced (T-16)."""
    reported_by: Literal["connector", "server"]
    """`server` when the connector never delivered a result (orphan, cancel while queued)."""
    agent_setup: AgentSetupRecord | None = None
    """What the agent ran with, by names and digests (agent-profiles.md AP-3); `None` for
    API-key turns, server-written results and turns before it was recorded."""
