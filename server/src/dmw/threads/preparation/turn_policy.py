"""What a turn's preparation is configured with and requires: the size and default limits,
a `reply` turn's capabilities, the agent setup and the memory index (threads.md T-4)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol

from dmw.content.public.process import AtLeastRequirement, EqualsRequirement
from dmw.threads.preparation.compaction import estimated_tokens
from dmw.threads.preparation.step_catalogue.catalogue import READ_REACH
from dmw.threads.protocol.turns import AgentSetupKind

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.public.process import CapabilityRequirement
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.ports import PersonalMemoryPolicyName
    from dmw.threads.protocol.turns import InputBlock, TurnTools

REPLY_REQUIREMENTS: Final = (EqualsRequirement(capability="text", equals=True),)
TOOLS_REQUIREMENT: Final = EqualsRequirement(capability="tools", equals=True)
"""What a turn that may call DMW's tools requires of its LLM."""


def reply_requirements(dmw_tools: Sequence[str]) -> tuple[CapabilityRequirement, ...]:
    """What a `reply` turn requires: text, and tools when it may call DMW's."""
    if not dmw_tools:
        return REPLY_REQUIREMENTS
    return (*REPLY_REQUIREMENTS, TOOLS_REQUIREMENT)


def reply_context_requirement(
    blocks: Sequence[InputBlock], characters_per_token: int
) -> AtLeastRequirement:
    """A prepared `reply` requires an estimated minimum for the prepared input, at
    `characters_per_token`: only the newly prepared text, not what a continued session
    holds, tool schemas or results, or room for the answer. With no fact about the model's
    window it is unknown, and the turn runs with a warning (D17). Built provisionally,
    awaiting acceptance: steps state their own minimum."""
    text = "".join(block.text for block in blocks)
    return AtLeastRequirement(
        capability="context_tokens", at_least=estimated_tokens(text, characters_per_token)
    )


@dataclass(frozen=True, slots=True)
class PreparationPolicy:
    maximum_turn_input_bytes: int
    characters_per_token: int
    default_timeout_seconds: int
    default_maximum_tool_rounds: int
    server_version: str


READ_MEMORIES_TOOL: Final = "read_memories"
SAVE_MEMORY_TOOL: Final = "save_memory"
READ_THREAD_ENTRIES_TOOL: Final = "read_thread_entries"
READ_SOURCE_TEXT_TOOL: Final = "read_source_text"


def with_read_reach(tools: TurnTools, *, may_call_tools: bool) -> TurnTools:
    """A turn's tools with the Run's reads added (threads.md T-3a): every turn, step, reply
    or talk, reads what its host may read, whatever its step names. A route reported to lack
    tool calls gets none added (D17); its own tools are its turn's."""
    if not may_call_tools:
        return tools
    reached = list(dict.fromkeys((*tools.dmw, *READ_REACH)))
    return tools.model_copy(update={"dmw": reached})


def effective_dmw_tools(
    frozen: Sequence[str], personal_policy: PersonalMemoryPolicyName
) -> list[str]:
    """D-4: the host's current preference supersedes the frozen save-memory opt-in."""
    tools = [tool for tool in frozen if tool != SAVE_MEMORY_TOOL]
    if personal_policy != "off":
        tools.append(SAVE_MEMORY_TOOL)
    return tools


def with_saving_requirement(
    requirements: Sequence[CapabilityRequirement], dmw_tools: Sequence[str]
) -> tuple[CapabilityRequirement, ...]:
    """D-4: a turn offered `save_memory` needs tool calls of its LLM, whatever its step declares."""
    if SAVE_MEMORY_TOOL not in dmw_tools or TOOLS_REQUIREMENT in requirements:
        return tuple(requirements)
    return (*requirements, TOOLS_REQUIREMENT)


class MemoryIndex(Protocol):
    """The memory index of a turn (memory.md MEM-3), from `dmw.threads.memories`."""

    async def index_for_turn(
        self, project_id: ProjectId, host: UserId, *, can_save: bool
    ) -> tuple[str, ...]: ...


def turn_agent_setup(thread: AgentSetupKind, requested: AgentSetupKind) -> AgentSetupKind:
    """DMW only wins: the Thread's setting or the request can each require it (AP-6)."""
    if AgentSetupKind.DMW_ONLY in {thread, requested}:
        return AgentSetupKind.DMW_ONLY
    return AgentSetupKind.EXTEND
