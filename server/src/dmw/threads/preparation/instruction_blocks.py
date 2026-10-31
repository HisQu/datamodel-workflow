"""The blocks that instruct a turn's agent (threads.md T-4; WD-1+3 VA-05, D-2).

Every session of a Run, shared or isolated, opens with the run's agent instructions (F-4); the
Run's own session also with the history preamble. On an API route the run's instructions become
the session's system message. A step's own agent
instructions go in that step's turn as a block of their own, in every session mode, so they
never become the shared session's: a later step without its own doesn't inherit them. A talk, a
run of the reviewed step, sends the reviewed turn's block again only where its session opens
fresh: a continued or resumed session holds it, and a rebuilt talk's earlier exchange carries it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.refs import VersionRef
from dmw.threads.preparation.preamble import history_preamble
from dmw.threads.protocol.turns import AgentSessionMode, InputBlock, InputPurpose

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content import ContentModule
    from dmw.content.public.process import AgentStepDefinition
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.domain.turn_entries import TurnRequestedPayload


@dataclass(frozen=True, slots=True)
class StepInstructions:
    """A step's own agent instructions: the prompt version and the block that sends it."""

    reference: VersionRef
    block: InputBlock


async def step_instructions(
    content: ContentModule, step: AgentStepDefinition
) -> StepInstructions | None:
    """The step's own instructions as written, or `None` where it has none."""
    if step.agent_instructions is None:
        return None
    reference = VersionRef.parse(step.agent_instructions)
    prompt = await content.process_items.open_prompt(reference)
    return StepInstructions(
        reference, InputBlock(purpose=InputPurpose.STEP_INSTRUCTIONS, text=prompt.text)
    )


def reviewed_instructions(request: TurnRequestedPayload) -> StepInstructions | None:
    """The step's own instructions as this turn sent them, frozen; `None` where it sent none:
    a continued talk, a step without its own, and every turn recorded before them."""
    blocks = [block for block in request.input if block.purpose is InputPurpose.STEP_INSTRUCTIONS]
    pin = request.versions_used.step_instructions
    if not blocks or pin is None:
        return None
    return StepInstructions(VersionRef.parse(pin), blocks[0])


async def session_opening_blocks(  # noqa: PLR0913 - what opens a session, by keyword
    content: ContentModule,
    settings: ThreadSettings,
    path: Sequence[ThreadEntry],
    mode: AgentSessionMode,
    *,
    excluded: frozenset[int],
    names: Mapping[str, str],
) -> list[InputBlock]:
    """What opens a conversation this turn starts: the run's instructions, in every session of
    the Run (F-4); then, in the Run's own session, the history so far without the messages this
    turn answers (`excluded`). An isolated session sees only its step's input."""
    if not mode.starts_conversation:
        return []
    blocks: list[InputBlock] = []
    if settings.agent_instructions is not None:
        prompt = await content.process_items.open_prompt(
            VersionRef.parse(settings.agent_instructions)
        )
        blocks.append(InputBlock(purpose=InputPurpose.AGENT_INSTRUCTIONS, text=prompt.text))
    if mode is AgentSessionMode.FRESH:
        preamble = history_preamble(settings.history_preamble, path, excluded=excluded, names=names)
        blocks.append(InputBlock(purpose=InputPurpose.HISTORY_PREAMBLE, text=preamble))
    return blocks
