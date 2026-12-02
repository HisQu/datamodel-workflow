"""What a step, a talk or a reply contributes to a turn (threads.md T-4): the parts the turn
builder (`turn_builder.py`) assembles into the frozen input and its record."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.threads.domain.path_corrections import CORRECT_RESULT_TOOL
from dmw.threads.domain.turn_entries import ExpectedOutput, OutputKind
from dmw.threads.preparation.turn_policy import REPLY_REQUIREMENTS
from dmw.threads.protocol.turns import TurnLimits

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.public.process import CapabilityRequirement
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.turn_entries import (
        CompactionReport,
        PlaceholderUse,
        TalkUse,
        TurnSkill,
    )
    from dmw.threads.preparation.instruction_blocks import StepInstructions
    from dmw.threads.preparation.turn_policy import PreparationPolicy
    from dmw.threads.protocol.draft_messages import StepDraft
    from dmw.threads.protocol.turns import (
        AgentSessionRequest,
        AgentSetupKind,
        InputBlock,
        TurnTools,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class TurnBody:
    """What the step, the talk or the reply contributes to a turn."""

    prompt_block: InputBlock | None
    step: VersionRef | None
    prompt: VersionRef | None
    placeholder_uses: tuple[PlaceholderUse, ...]
    input_entries: tuple[int, ...]
    compaction: CompactionReport | None
    tools: TurnTools
    skills: tuple[TurnSkill, ...]
    expected: ExpectedOutput
    limits: TurnLimits
    requirements: tuple[CapabilityRequirement, ...]
    isolated: bool
    item_tools: tuple[VersionRef, ...] = ()
    """The tool versions the step itself lets its agent run (W2-6)."""
    input_values: Mapping[str, JsonValue] = field(default_factory=lambda: MappingProxyType({}))
    """The values module B resolved for the step's slots, rendered in the prompt."""
    history: InputBlock | None = None
    """A rebuilt talk's earlier exchange (`talk_turns.py`)."""
    session: AgentSessionRequest | None = None
    """A talk's session, decided by its earlier turn; `None` is chosen as for any turn."""
    agent_setup: AgentSetupKind | None = None
    """A talk's agent setup: its earlier turn's, which a resumed session was made with;
    `None` follows the Thread's settings and the request."""
    talk: TalkUse | None = None
    instructions: StepInstructions | None = None
    """The step's own agent instructions, a block in its turn (D-2); a talk's are the reviewed
    turn's, sent again only where its session opens fresh. `None` for a reply and a step
    without its own."""
    draft: StepDraft | None = None
    """The draft file the turn writes its output into (threads.md T-3b): a step's or a
    talk's whose output is instance data; `None` for every other turn, which is then offered
    no tool that reads a draft."""


def reply_turn_body(view: PathView, policy: PreparationPolicy, *, correctable: bool) -> TurnBody:
    """`correctable`: a review waits that offers a talk with the agent that made what it shows,
    on a route that can call tools; the reply may then hand the person's correction to it
    (F105), whatever other reply tools the Thread has (Johannes, 25 Nov 14:16, "by default")."""
    tools = view.settings.reply_tools
    if correctable:
        tools = tools.model_copy(update={"dmw": [*tools.dmw, CORRECT_RESULT_TOOL]})
    return TurnBody(
        prompt_block=None,
        step=None,
        prompt=None,
        placeholder_uses=(),
        input_entries=(),
        compaction=None,
        tools=tools,
        skills=(),
        expected=ExpectedOutput(
            kind=OutputKind.TEXT,
            required=False,
            label_list=None,
            document=None,
            allowed_item_kinds=view.settings.reply_item_kinds,
        ),
        limits=TurnLimits(
            timeout_seconds=policy.default_timeout_seconds,
            maximum_tool_rounds=policy.default_maximum_tool_rounds,
        ),
        requirements=REPLY_REQUIREMENTS,
        isolated=False,
    )
