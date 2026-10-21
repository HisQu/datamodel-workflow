"""How a companion application knows a DMW account (ADR-0024).

Module A keeps one link per `(app, user)`: a random, never recycled `app_subject` that the
OIDC engine emits as `sub` and the app uses as its local user name. The link is
pseudonymous: A can resolve it, nobody else can, and it carries no name, email or
affiliation. A link ends only by a recorded tombstone; the same account may then get a new
link with a new subject, and the old subject still resolves for history.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self, override

from dmw.accounts.domain.values import invalid_value
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.identifiers import CompanionLinkId
    from dmw.kernel.ids import UserId

_APP_ID_PATTERN: Final = re.compile(r"[a-z][a-z0-9_]{0,62}")
ACTOR_KEY_MAXIMUM_LENGTH: Final = 200


@dataclass(frozen=True, slots=True)
class CompanionAppId:
    """The installation-local name of a companion application, such as `researchspace`."""

    name: str

    def __post_init__(self) -> None:
        if _APP_ID_PATTERN.fullmatch(self.name) is None:
            raise invalid_value(
                field="app_id",
                rule="format",
                message="An app ID is a lowercase letter, then lowercase letters, digits or "
                "underscores (at most 63 characters).",
            )

    @classmethod
    def parse(cls, text: str) -> Self:
        return cls(text.strip())

    @override
    def __str__(self) -> str:
        return self.name


class CompanionLinkState(StrEnum):
    LINKED = "linked"
    TOMBSTONED = "tombstoned"
    """Ended on purpose. The subject still resolves for earlier proposals; it logs nobody in."""


class CompanionLinkEvent(StrEnum):
    TOMBSTONE = "tombstone"


COMPANION_LINK_STATE_MACHINE: Final = StateMachine[CompanionLinkState, CompanionLinkEvent](
    name="companion_link",
    transitions=[
        Transition(
            CompanionLinkState.LINKED, CompanionLinkEvent.TOMBSTONE, CompanionLinkState.TOMBSTONED
        ),
    ],
)


@dataclass(frozen=True, slots=True)
class CompanionActorAlias:
    """An earlier local actor key of the same person in the app, recorded by an administrator
    who proved both accounts (ADR-0024, account linking). Matching emails never create one."""

    actor_key: str
    recorded_by: UserId
    recorded_at: datetime
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CompanionActorLink:
    id: CompanionLinkId
    app_id: CompanionAppId
    user_id: UserId
    app_subject: str
    issuer: str
    """The exact issuer that emits `app_subject` as `sub`."""
    state: CompanionLinkState
    linked_at: datetime
    aliases: tuple[CompanionActorAlias, ...]
    tombstoned_at: datetime | None
    tombstoned_by: UserId | None
    tombstone_reason: str | None

    @property
    def local_actor_key(self) -> str:
        """The user name ResearchSpace-like apps get as `preferred_username`."""
        return self.app_subject

    def names_actor_key(self, actor_key: str) -> bool:
        return actor_key == self.app_subject or any(
            alias.actor_key == actor_key for alias in self.aliases
        )
