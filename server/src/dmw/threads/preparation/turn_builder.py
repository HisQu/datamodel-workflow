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
    InputSource,
    SelectorSource,
    SessionMode,
    step_declarations,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import VersionRef
from dmw.threads.capabilities.route_status import choose_route
from dmw.threads.domain.turn_entries import (
    PlaceholderUse,
    StepPlacement,
    TurnRequestedPayload,
    TurnSkill,
    VersionsUsed,
)
from dmw.threads.preparation.compaction import compact
from dmw.threads.preparation.few_shot_examples import ranking_for
from dmw.threads.preparation.given_tools import GivenTool, step_item_tools, turn_item_tools
from dmw.threads.preparation.instruction_blocks import session_opening_blocks, step_instructions
from dmw.threads.preparation.preamble import (
    pending_messages_block,
    subject_reference_line,
    thread_reference_line,
)
from dmw.threads.preparation.prompt_parts import (
    FilledPart,
    PromptPart,
    PromptParts,
    unfilled_part,
)
from dmw.threads.preparation.step_catalogue.catalogue import step_dmw_tools
from dmw.threads.preparation.talk_turns import EARLIER_EXCHANGE, talk_body
from dmw.threads.preparation.turn_bodies import TurnBody, reply_turn_body
from dmw.threads.preparation.turn_inputs import (
    InputContext,
    expected_output,
    fitted_values,
    input_text,
    render_template,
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
    from dmw.threads.ports import MemoryPermissions
    from dmw.threads.preparation.selector_reads import SelectorReader, Subject
    from dmw.threads.preparation.talk_turns import TalkPlan
    from dmw.threads.preparation.turn_policy import MemoryIndex, PreparationPolicy
    from dmw.threads.protocol.capabilities import CapabilityReport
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


@dataclass(frozen=True, slots=True)
class PreparedTurn:
    payload: TurnRequestedPayload
    requirements: tuple[CapabilityRequirement, ...]


@dataclass(frozen=True, slots=True)
class _Placeholders:
    texts: dict[str, tuple[str, ...]]
    uses: dict[str, PlaceholderUse]
    label_lists: dict[str, VersionRef]
    input_entries: tuple[int, ...]


@final
class TurnBuilder:
    __slots__ = ("_content", "_memories", "_memory_permissions", "_policy", "_selectors")

    def __init__(
        self,
        content: ContentModule,
        selectors: SelectorReader,
        policy: PreparationPolicy,
        memory_permissions: MemoryPermissions | None,
    ) -> None:
        self._content = content
        self._selectors = selectors
        self._policy = policy
        self._memory_permissions = memory_permissions
        self._memories: MemoryIndex | None = None

    def connect_memories(self, memories: MemoryIndex) -> None:
        """Connected after the memories are built: they read Thread entries."""
        self._memories = memories

    async def build(  # noqa: PLR0913 - the turn's whole context, the report by keyword
        self,
        view: PathView,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
        names: Mapping[str, str],
        *,
        report: CapabilityReport | None,
    ) -> PreparedTurn:
        """`report`: the host connector's latest, whose route statuses decide the route."""
        settings = view.settings
        choice = choose_route(settings.routes_for(plan.step_key), report)
        route = choice.route
        if plan.talk is not None:
            body = await talk_body(
                self._content, path, plan.talk, route=route, attached=view.attached_connector
            )
        elif plan.turn_kind is TurnKind.STEP:
            body = await self._step_body(view, outline, path, plan)
        else:
            body = reply_turn_body(view, self._policy)
        tools, given = await turn_item_tools(self._content, body.tools, body.item_tools, path, plan)
        personal_policy = (
            await self._memory_permissions.personal_policy(UserId.parse(view.host))
            if self._memory_permissions is not None
            else "off"
        )
        tools = tools.model_copy(update={"dmw": effective_dmw_tools(tools.dmw, personal_policy)})
        if plan.turn_kind is not TurnKind.STEP:  # a reply needs tools once it may run one
            body = replace(body, requirements=reply_requirements(tools.dmw))
        else:
            body = replace(body, requirements=with_saving_requirement(body.requirements, tools.dmw))
        body = replace(body, tools=tools)
        agent_setup = body.agent_setup or turn_agent_setup(settings.agent_setup, plan.agent_setup)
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
        self._check_size(blocks)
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
            next_route=choice.next_route,
            agent_setup=agent_setup,
            input_values=dict(body.input_values),
            item_tools=tuple(str(tool.reference) for tool in given),
            talk=body.talk,
        )
        requirements = (
            body.requirements
            if plan.turn_kind is TurnKind.STEP
            else (
                *body.requirements,
                reply_context_requirement(blocks, self._policy.characters_per_token),
            )
        )
        return PreparedTurn(payload=payload, requirements=requirements)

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
        values = await fitted_values(
            self._content,
            step,
            step_declarations(step, None).inputs,
            plan,
            view=view,
            outline=outline,
        )
        plan = replace(plan, input_values=values)
        prompt_reference = VersionRef.parse(step.prompt)
        template = (await self._content.process_items.open_prompt(prompt_reference)).template()
        placeholders = await self._placeholders(view, outline, path, plan, step)
        levels, compaction = compact(
            step.context_compaction,
            {name: len(texts) for name, texts in placeholders.texts.items()},
            lambda chosen: render_template(template, placeholders.texts, chosen),
            characters_per_token=self._policy.characters_per_token,
        )
        limits = step.limits
        return TurnBody(
            prompt_block=InputBlock(
                purpose=InputPurpose.STEP_PROMPT,
                text=render_template(template, placeholders.texts, levels),
            ),
            step=step_reference,
            prompt=prompt_reference,
            placeholder_uses=tuple(
                use.model_copy(update={"reduction_level": levels.get(name, 0)})
                for name, use in placeholders.uses.items()
            ),
            input_entries=placeholders.input_entries,
            compaction=compaction,
            tools=TurnTools(
                dmw=step_dmw_tools(step),
                skill_servers=list(step.tools.skill_servers),
                agent_skills=[],
            ),
            skills=await self._skills(step),
            item_tools=await step_item_tools(self._content, step),
            expected=expected_output(step, placeholders.label_lists, view),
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
            input_values=values,
            instructions=await step_instructions(self._content, step),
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
        """Each part the step's prompt fills itself, and the prompt, as its turn would send
        them now (F148): the same values, fill and compaction as `build`. A part whose input
        has no value or output yet waits; one that fails otherwise carries the run's problem.
        The prompt is `None` while a part can't be filled. Writes nothing."""
        step = await self._agent_step(self._step_reference(outline, plan))
        unfitted: DmwError | None = None
        try:
            values = await fitted_values(
                self._content,
                step,
                step_declarations(step, None).inputs,
                plan,
                view=view,
                outline=outline,
            )
        except DmwError as error:
            # Values that don't fit yet leave every input part unfilled; selectors still fill.
            unfitted = error
        else:
            plan = replace(plan, input_values=values)
        subject = await self._selectors.subject(view.bindings)
        context = InputContext(view=view, outline=outline, path=path, plan=plan)
        filled: dict[str, FilledPart] = {}
        unfilled: dict[str, PromptPart] = {}
        for name, source in step.placeholders.items():
            slot = source.input if isinstance(source, InputSource) else None
            try:
                if slot is not None and unfitted is not None:
                    raise unfitted
                filled[name] = await self._fill_part(name, source, context, subject, step)
            except DmwError as error:
                unfilled[name] = unfilled_part(name, source, error)
        levels: Mapping[str, int] = {}
        prompt: str | None = None
        if not unfilled:
            prompt_reference = VersionRef.parse(step.prompt)
            template = (await self._content.process_items.open_prompt(prompt_reference)).template()
            texts = {name: part.texts for name, part in filled.items()}
            levels, _ = compact(
                step.context_compaction,
                {name: len(part) for name, part in texts.items()},
                lambda chosen: render_template(template, texts, chosen),
                characters_per_token=self._policy.characters_per_token,
            )
            prompt = render_template(template, texts, levels)
        parts = tuple(
            unfilled[name] if name in unfilled else filled[name].part(levels.get(name, 0), source)
            for name, source in step.placeholders.items()
        )
        return PromptParts(prompt=prompt, parts=parts)

    async def _placeholders(
        self,
        view: PathView,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
        step: AgentStepDefinition,
    ) -> _Placeholders:
        subject: Subject | None = await self._selectors.subject(view.bindings)
        context = InputContext(view=view, outline=outline, path=path, plan=plan)
        filled = [
            await self._fill_part(name, source, context, subject, step)
            for name, source in step.placeholders.items()
        ]
        return _Placeholders(
            texts={part.use.placeholder: part.texts for part in filled},
            uses={part.use.placeholder: part.use for part in filled},
            label_lists={
                part.use.placeholder: part.label_list
                for part in filled
                if part.label_list is not None
            },
            input_entries=tuple(
                sorted({entry for part in filled if (entry := part.use.input_entry) is not None})
            ),
        )

    async def _fill_part(
        self,
        name: str,
        source: SelectorSource | InputSource,
        context: InputContext,
        subject: Subject | None,
        step: AgentStepDefinition,
    ) -> FilledPart:
        """One placeholder's text at each reduction level, and how it was filled: the one
        fill a turn and a read of its parts share."""
        if isinstance(source, SelectorSource):
            ranking = ranking_for(context, step, source)
            rendered = await self._selectors.render(
                source.selector, context.view.bindings, subject, ranking
            )
            return FilledPart(
                texts=rendered.levels,
                use=PlaceholderUse(
                    placeholder=name,
                    source="selector",
                    selector_kind=source.selector.kind,
                    selector_version=source.selector.version,
                    references_read=rendered.references_read,
                    input_entry=ranking.entry if ranking is not None else None,
                    reduction_level=0,
                ),
                label_list=rendered.resolved,
            )
        text, entry = input_text(
            context, slot=source.input, required=step.inputs[source.input].required
        )
        return FilledPart(
            texts=(text,),
            use=PlaceholderUse(
                placeholder=name,
                source="input",
                selector_kind=None,
                selector_version=None,
                references_read=(),
                input_entry=entry,
                reduction_level=0,
            ),
            label_list=None,
        )

    def _check_size(self, blocks: Sequence[InputBlock]) -> None:
        size = sum(len(block.text.encode()) for block in blocks)
        if size > self._policy.maximum_turn_input_bytes:
            raise DmwError(
                ErrorCode.CONTEXT_LIMIT_EXCEEDED,
                "The turn's input is larger than the server sends in one turn.",
                details={
                    "input_bytes": size,
                    "setting": "threads.maximum_turn_input_bytes",
                },
            )
