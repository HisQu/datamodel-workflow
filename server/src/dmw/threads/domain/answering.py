"""When the agent answers: pure functions over messages and the policy (threads.md T-6).

A message addresses the agent when its mentions include the agent or its text contains
the configured agent mention (`@agent`). This is computed once, at append, and stored.
Which uncovered messages are pending depends on the Thread's answering policy.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.domain.entries import AgentMention
from dmw.threads.domain.settings import AnsweringPolicy

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.entries import Mention


@dataclass(frozen=True, slots=True)
class UncoveredMessage:
    """A message on the path that no turn has covered yet."""

    number: int
    author_user_id: str
    text: str
    addresses_agent: bool


def addresses_agent(text: str, mentions: Sequence[Mention], *, agent_mention: str) -> bool:
    if any(isinstance(mention, AgentMention) for mention in mentions):
        return True
    return agent_mention.casefold() in text.casefold()


def counts_for_policy(message: UncoveredMessage, policy: AnsweringPolicy) -> bool:
    """Whether an uncovered message makes the agent answer under `policy`. With the
    default policy, talk between humans causes no model call."""
    match policy:
        case AnsweringPolicy.ADDRESSED_OR_STEP_DUE:
            return message.addresses_agent
        case AnsweringPolicy.EVERY_MESSAGE:
            return True


def pending_messages(
    uncovered: Sequence[UncoveredMessage], policy: AnsweringPolicy
) -> tuple[UncoveredMessage, ...]:
    """The messages the next turn hands over, in log order."""
    return tuple(message for message in uncovered if counts_for_policy(message, policy))
