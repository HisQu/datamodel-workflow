"""Build and hash frozen turn input from resolved, compacted step prompts (threads.md T-4).

Replies answer pending messages; talks use the reviewed step's prompt and session.
Fresh sessions add instructions and history; isolated sessions receive the step's input.
Every turn's tools follow the host's current personal memory preference (D-4).

Preparation raises `DmwError` on a problem; the runner records it and leaves the step due.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, final

from dmw.content.public.process import (
    AgentStepDefinition,
    SessionMode,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import VersionRef
from dmw.threads.capabilities.reasoning_levels import with_preferred_effort
from dmw.threads.capabilities.resolution import route_capabilities
from dmw.threads.capabilities.route_status import RouteChoice, RouteRuns, choose_route
from dmw.threads.domain.path_corrections import CORRECT_RESULT_TOOL
from dmw.threads.domain.turn_entries import (
    StepPlacement,
    TurnRequestedPayload,
    TurnSkill,
    VersionsUsed,
)
from dmw.threads.ports import NO_PREFERRED_LEVELS
from dmw.threads.preparation.given_tools import GivenTool, step_item_tools, turn_item_tools
from dmw.threads.preparation.instruction_blocks import session_opening_blocks, step_instructions
from dmw.threads.preparation.preamble import (
    pending_messages_block,
    subject_reference_line,
    thread_reference_line,
)
from dmw.threads.preparation.prompt_filling import PromptFiller
from dmw.threads.preparation.step_catalogue.catalogue import step_dmw_tools, with_draft_tools
from dmw.threads.preparation.step_drafts import step_draft
from dmw.threads.preparation.talk_turns import (
    CORRECTION_LINE,
    EARLIER_EXCHANGE,
    correctable_review,
    talk_body,
)
from dmw.threads.preparation.turn_bodies import TurnBody, reply_turn_body
from dmw.threads.preparation.turn_inputs import (
    expected_output,
    turn_note,
)
from dmw.threads.preparation.turn_policy import (
    READ_MEMORIES_TOOL,
    READ_SOURCE_TEXT_TOOL,
    READ_THREAD_ENTRIES_TOOL,
    SAVE_MEMORY_TOOL,
    effective_dmw_tools,
    reply_context_requirement,
    reply_requirements,
    turn_agent_setup,
    with_read_reach,
    with_saving_requirement,
)
from dmw.threads.protocol.codec import turn_input_digest
from dmw.threads.protocol.turns import (
    AgentSessionMode,
    AgentSessionRequest,
    AgentSetupKind,
    InputBlock,
    InputPurpose,
    TurnKind,
    TurnLimits,
    TurnTools,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import CapabilityRequirement
    from dmw.threads.domain.answering import UncoveredMessage
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.ports import MemoryPermissions, ReasoningLevelPreferences
    from dmw.threads.preparation.prompt_parts import PromptParts
    from dmw.threads.preparation.selector_reads import SelectorReader
    from dmw.threads.preparation.talk_turns import TalkPlan
    from dmw.threads.preparation.turn_policy import MemoryIndex, PreparationPolicy
    from dmw.threads.protocol.capabilities import CapabilityReport
    from dmw.threads.protocol.draft_messages import StepDraft
    from dmw.threads.protocol.turns import TurnRoute

type SessionChooser = Callable[
    [bool, TurnRoute, tuple[str, ...], AgentSetupKind], Awaitable[AgentSessionRequest]
]
"""(isolated, route, skill servers, agent setup) → the session the turn runs in (T-5)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class TurnPlan:
    """What to prepare: a reply, a Workflow step by key, or a step version ad hoc."""

    turn_id: str
    turn_kind: TurnKind
    step_key: str | None
    step: VersionRef | None
    """The step version; `None` takes the Workflow's step for `step_key`."""
    covers: tuple[UncoveredMessage, ...]
    input_entries: Mapping[str, int]
    """Ad-hoc runs: input slot → the entry whose output fills it."""
    requested_by: str | None
    choose_session: SessionChooser
    agent_setup: AgentSetupKind = AgentSetupKind.EXTEND
    """`dmw_only` when the request asks for it ("Try with DMW only", AP-6)."""
    input_values: Mapping[str, JsonValue] = field(default_factory=lambda: MappingProxyType({}))
    """Values for the step's declared inputs (ADR-0032 D7), checked against them; each
    fills the slot a placeholder reads."""
    talk: TalkPlan | None = None
    """A person's talk with the agent of the reviewed step `step_key` (F105)."""


class FallbackTooLarge(Exception):  # noqa: N818 - a refusal the route choice handles
    """The turn prepared on fallback `route` is larger than the server sends (Q-93, R3): a
    later fallback, continuing a session, may fit."""

    def __init__(self, route: TurnRoute) -> None:
        super().__init__("The turn prepared on this fallback is too large to send.")
        self.route = route


@dataclass(frozen=True, slots=True)
class PreparedTurn:
    payload: TurnRequestedPayload
    requirements: tuple[CapabilityRequirement, ...]
    fell_back: TurnRoute | None = None
    """The fallback route the turn was prepared on (Q-93), as the Thread allows it; `None`
    on the Thread's own route."""


@final
class TurnBuilder:
    __slots__ = (
        "_content",
        "_memories",
        "_memory_permissions",
        "_policy",
        "_prompts",
        "_reasoning_levels",
    )

    def __init__(
        self,
        content: ContentModule,
        selectors: SelectorReader,
        policy: PreparationPolicy,
        memory_permissions: MemoryPermissions | None,
        reasoning_levels: ReasoningLevelPreferences | None = None,
    ) -> None:
        self._content = content
        self._prompts = PromptFiller(content, selectors, policy)
        self._policy = policy
        self._memory_permissions = memory_permissions
        self._reasoning_levels = reasoning_levels
        self._memories: MemoryIndex | None = None

    def connect_memories(self, memories: MemoryIndex) -> None:
        """Connected after the memories are built: they read Thread entries."""
        self._memories = memories

    async def _with_levels(
        self,
        host: str,
        choice: RouteChoice,
        report: CapabilityReport | None,
        session: AgentSessionRequest | None,
    ) -> tuple[TurnRoute, TurnRoute | None]:
        """The chosen route and the next one as the turn runs them (`with_preferred_effort`):
        `session` is a talk's own, decided by its earlier turn."""
        preferred = (
            await self._reasoning_levels.preferred_levels(UserId.parse(host))
            if self._reasoning_levels is not None
            else NO_PREFERRED_LEVELS
        )
        mode = None if session is None else session.mode
        route = with_preferred_effort(choice.route, report, preferred, session=mode)
        if choice.next_route is None:
            return route, None
        return route, with_preferred_effort(choice.next_route, report, preferred, session=mode)

    async def build(  # noqa: PLR0913 - the turn's whole context, the report by keyword
        self,
        view: PathView,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
        names: Mapping[str, str],
        *,
        report: CapabilityReport | None,
        runs: RouteRuns | None = None,
    ) -> PreparedTurn:
        """`report`: the host connector's latest, whose route statuses decide the route;
        `runs`: whether a fallback route can run this turn (Q-93)."""
        settings = view.settings
        candidates = settings.routes_for(plan.step_key)
        choice = choose_route(candidates, report, runs)
        if plan.talk is not None:
            body = await talk_body(
                self._content, path, plan.talk, route=choice.route, attached=view.attached_connector
            )
        elif plan.turn_kind is TurnKind.STEP:
            body = await self._step_body(view, outline, path, plan)
        else:
            correctable = correctable_review(view, path) is not None and _may_call_tools(
                choice.route, report
            )
            body = reply_turn_body(view, self._policy, correctable=correctable)
        # "Standard" runs with the host's preferred level, before the session is chosen: a
        # session continues only on the route it was opened with, level included.
        route, next_route = await self._with_levels(view.host, choice, report, body.session)
        tools, given = await turn_item_tools(self._content, body.tools, body.item_tools, path, plan)
        tools = with_read_reach(tools, may_call_tools=_may_call_tools(route, report))
        personal_policy = (
            await self._memory_permissions.personal_policy(UserId.parse(view.host))
            if self._memory_permissions is not None
            else "off"
        )
        dmw = with_draft_tools(
            effective_dmw_tools(tools.dmw, personal_policy), has_draft=body.draft is not None
        )
        tools = tools.model_copy(update={"dmw": dmw})
        if plan.turn_kind is not TurnKind.STEP:  # a reply needs tools once it may run one
            body = replace(body, requirements=reply_requirements(tools.dmw))
        else:
            body = replace(body, requirements=with_saving_requirement(body.requirements, tools.dmw))
        body = replace(body, tools=tools)
        # A talk keeps its earlier turn's setup; a retry asking for DMW only is rebuilt with it.
        setup = body.agent_setup or settings.agent_setup
        agent_setup = turn_agent_setup(setup, plan.agent_setup)
        session = body.session or await plan.choose_session(
            body.isolated, route, tuple(body.tools.skill_servers), agent_setup
        )
        fresh = session.mode is AgentSessionMode.FRESH
        # A talk's reviewed instructions go again only into a session that opens fresh.
        instructions = body.instructions if body.talk is None or fresh else None
        excluded = frozenset(message.number for message in plan.covers)
        blocks = await session_opening_blocks(
            self._content, view.settings, path, session.mode, excluded=excluded, names=names
        )
        if body.history is not None:
            blocks.append(body.history)
        if instructions is not None:
            blocks.append(instructions.block)
        if body.prompt_block is not None:
            blocks.append(body.prompt_block)
        # A curator's send-back comment is input to the step it sent back to (ADR-0026 Q6).
        sent_back = (
            view.sent_back_comments.get(plan.step_key) if plan.step_key is not None else None
        )
        handed_over = (*plan.covers, sent_back) if sent_back is not None else plan.covers
        if handed_over:
            blocks.append(
                InputBlock(
                    purpose=InputPurpose.PENDING_MESSAGES,
                    text=pending_messages_block(handed_over, names),
                )
            )
        note = await self._turn_note(view, path, body, given)
        blocks.append(InputBlock(purpose=InputPurpose.TURN_NOTE, text=note))
        fell_back = None if choice.route == candidates[0] else choice.route
        try:
            self._check_size(blocks, body.draft)
        except DmwError as error:
            if fell_back is None:
                raise
            raise FallbackTooLarge(fell_back) from error
        payload = TurnRequestedPayload(
            kind="turn_requested",
            turn_id=plan.turn_id,
            turn_kind=plan.turn_kind,
            step_key=plan.step_key,
            step=str(body.step) if body.step is not None else None,
            covers=tuple(message.number for message in plan.covers),
            based_on_entry=view.last_number,
            input=tuple(blocks),
            input_digest=turn_input_digest(blocks),
            versions_used=VersionsUsed(
                workflow=view.workflow if plan.turn_kind is TurnKind.STEP else None,
                step=str(body.step) if body.step is not None else None,
                prompt=str(body.prompt) if body.prompt is not None else None,
                content_version=view.bindings.content_version,
                corpus_version=view.bindings.corpus_version,
                subject=view.bindings.subject,
                selection=view.bindings.selection,
                placeholders=body.placeholder_uses,
                input_entries=body.input_entries,
                agent_instructions=(
                    settings.agent_instructions if session.mode.starts_conversation else None
                ),
                step_instructions=(
                    str(instructions.reference) if instructions is not None else None
                ),
                history_preamble=(
                    settings.history_preamble
                    if fresh
                    else EARLIER_EXCHANGE
                    if body.history is not None
                    else None
                ),
                compaction=body.compaction,
                server_version=self._policy.server_version,
                placement=self._placement(outline, plan),
            ),
            route=route,
            permission_profile=settings.permission_profile,
            tools=body.tools,
            session=session,
            limits=body.limits,
            expected_output=body.expected,
            requested_by=plan.requested_by,
            skills=body.skills,
            next_route=next_route,
            agent_setup=agent_setup,
            input_values=dict(body.input_values),
            item_tools=tuple(str(tool.reference) for tool in given),
            talk=body.talk,
            draft=body.draft,
        )
        requirements = (
            body.requirements
            if plan.turn_kind is TurnKind.STEP
            else (
                *body.requirements,
                reply_context_requirement(blocks, self._policy.characters_per_token),
            )
        )
        return PreparedTurn(
            payload=payload,
            requirements=requirements,
            fell_back=fell_back,
        )

    # ------------------------------------------------------------ parts

    async def _turn_note(
        self,
        view: PathView,
        path: Sequence[ThreadEntry],
        body: TurnBody,
        given: Sequence[GivenTool],
    ) -> str:
        """The tools and skills, references the turn may read, and its memory index."""
        note = turn_note(body.tools, body.skills, given)
        if CORRECT_RESULT_TOOL in body.tools.dmw:
            note = "\n".join((note, CORRECTION_LINE))
        if READ_THREAD_ENTRIES_TOOL in body.tools.dmw:
            note = "\n".join((note, thread_reference_line(view.thread_id, path)))
        if READ_SOURCE_TEXT_TOOL in body.tools.dmw and view.bindings.subject is not None:
            note = "\n".join((note, subject_reference_line(view.bindings.subject)))
        if self._memories is None or READ_MEMORIES_TOOL not in body.tools.dmw:
            return note
        index = await self._memories.index_for_turn(
            ProjectId.parse(view.project_id),
            UserId.parse(view.host),
            can_save=SAVE_MEMORY_TOOL in body.tools.dmw,
        )
        return "\n".join((note, *index))

    async def _step_body(
        self,
        view: PathView,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
    ) -> TurnBody:
        step_reference = self._step_reference(outline, plan)
        step = await self._agent_step(step_reference)
        filled = await self._prompts.fill(view, outline, path, plan, step)
        limits = step.limits
        expected = expected_output(step, filled.label_lists, view)
        return TurnBody(
            prompt_block=InputBlock(purpose=InputPurpose.STEP_PROMPT, text=filled.text),
            step=step_reference,
            prompt=VersionRef.parse(step.prompt),
            placeholder_uses=filled.uses,
            input_entries=filled.input_entries,
            compaction=filled.compaction,
            tools=TurnTools(
                dmw=step_dmw_tools(step),
                skill_servers=list(step.tools.skill_servers),
                agent_skills=[],
            ),
            skills=await self._skills(step),
            item_tools=await step_item_tools(self._content, step),
            expected=expected,
            limits=TurnLimits(
                timeout_seconds=(
                    limits.timeout_seconds
                    if limits is not None
                    else self._policy.default_timeout_seconds
                ),
                maximum_tool_rounds=(
                    limits.maximum_tool_rounds
                    if limits is not None
                    else self._policy.default_maximum_tool_rounds
                ),
            ),
            requirements=tuple(step.requirements),
            isolated=step.session.mode is SessionMode.ISOLATED,
            input_values=filled.values,
            instructions=await step_instructions(self._content, step),
            draft=step_draft(path, plan.step_key, expected),
        )

    async def _skills(self, step: AgentStepDefinition) -> tuple[TurnSkill, ...]:
        skills: list[TurnSkill] = []
        for use in step.skills:
            skill = await self._content.process_items.open_skill(VersionRef.parse(use.skill))
            skills.append(
                TurnSkill(
                    skill=use.skill,
                    name=skill.name,
                    description=skill.description,
                    use=use.use.value,
                )
            )
        return tuple(skills)

    @staticmethod
    def _placement(outline: WorkflowOutline | None, plan: TurnPlan) -> StepPlacement | None:
        """Where a step's turn's step is placed (W-13); none for a reply."""
        if plan.turn_kind is not TurnKind.STEP or outline is None or plan.step_key is None:
            return None
        outline_step = outline.step(plan.step_key)
        return None if outline_step is None else outline_step.placement

    def _step_reference(self, outline: WorkflowOutline | None, plan: TurnPlan) -> VersionRef:
        if plan.step is not None:
            return plan.step
        outline_step = (
            outline.step(plan.step_key)
            if outline is not None and plan.step_key is not None
            else None
        )
        if outline_step is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The Thread's Workflow has no step with this key.",
                details={"resource_kind": "step", "step_key": plan.step_key},
            )
        return outline_step.step

    async def _agent_step(self, reference: VersionRef) -> AgentStepDefinition:
        definition = (await self._content.process_items.open_step(reference)).definition
        if not isinstance(definition, AgentStepDefinition):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A human step is answered by participants, not run as an agent turn.",
                details={"field": "step", "step": str(reference)},
            )
        return definition

    async def prompt_parts(
        self,
        view: PathView,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
    ) -> PromptParts:
        """Each part the step's prompt fills itself, and the prompt, as `build` would fill
        them now (F148), through the same fill. Writes nothing."""
        step = await self._agent_step(self._step_reference(outline, plan))
        return await self._prompts.parts(view, outline, path, plan, step)

    def _check_size(self, blocks: Sequence[InputBlock], draft: StepDraft | None) -> None:
        """The input and a talk's starting draft travel in one `turn.start` frame."""
        size = sum(len(block.text.encode()) for block in blocks)
        size += len(draft.text.encode()) if draft is not None and draft.text is not None else 0
        if size > self._policy.maximum_turn_input_bytes:
            raise DmwError(
                ErrorCode.CONTEXT_LIMIT_EXCEEDED,
                "The turn's input is larger than the server sends in one turn.",
                details={
                    "input_bytes": size,
                    "setting": "threads.maximum_turn_input_bytes",
                },
            )


def _may_call_tools(route: TurnRoute, report: CapabilityReport | None) -> bool:
    """The route is not reported to lack tool calls; an unknown one may call them (D17). The
    report's own facts decide: a project override is not read here, so it never adds a tool."""
    if report is None:
        return True
    tools = route_capabilities(route, report, ()).resolved("tools")
    return tools is None or tools.value is not False
