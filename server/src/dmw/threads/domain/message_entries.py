"""Message entries: a request to the agent and what it mentions (threads.md T-6, T-13;
F70; W2-6)."""

from __future__ import annotations

from typing import Annotated, Final, Literal

from pydantic import Field, StringConstraints, model_validator

from dmw.threads.domain.values import ThreadEntryRefText, ThreadsModel, VersionRefText

MAXIMUM_MENTIONS: Final = 50


class EntryMention(ThreadsModel):
    """An entry `<thread id>#<number>` the message refers to (T-13)."""

    kind: Literal["entry"]
    entry: ThreadEntryRefText


class ToolMention(ThreadsModel):
    """A tool version given to the agent ("Add… a tool"): the turn answering the message
    may run it through `run_tool` (W2-6)."""

    kind: Literal["tool"]
    tool: VersionRefText


type Mention = Annotated[EntryMention | ToolMention, Field(discriminator="kind")]
"""What a message may mention: context and tools given to the agent, never people or the
agent (F70)."""

_RETIRED_MENTION_KINDS: Final = frozenset({"user", "agent"})
"""Mentions of people and of the agent, in messages recorded before F70."""


class MessagePayload(ThreadsModel):
    """A request to the agent (F70; FR-THREAD-7 as amended by R2): the chat is for working
    with it, and people take part through the Workflow's person steps, not by mention."""

    kind: Literal["message"]
    text: Annotated[str, StringConstraints(min_length=1)]
    """Markdown."""
    mentions: tuple[Mention, ...] = Field(max_length=MAXIMUM_MENTIONS)
    addresses_agent: bool | None = Field(default=None, exclude_if=lambda value: value is None)
    """Recorded before F70 (28 Oct 2026) only: `False` marks talk between people, which no
    turn answers, so an old log means what it meant. Absent on newer messages."""

    @property
    def asks_the_agent(self) -> bool:
        return self.addresses_agent is not False

    @model_validator(mode="before")
    @classmethod
    def _people_unmentioned(cls, data: object) -> object:
        """Messages recorded before F70 may also mention people and the agent; those are
        read away, and the text still shows the name."""
        mentions = data.get("mentions") if isinstance(data, dict) else None
        if not isinstance(data, dict) or not isinstance(mentions, list):
            return data
        return data | {
            "mentions": [
                m
                for m in mentions
                if not (isinstance(m, dict) and m.get("kind") in _RETIRED_MENTION_KINDS)
            ]
        }
