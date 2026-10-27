"""Suggesting accounts to add to a project (F15), without listing the installation's accounts.

Only people who may manage a project's members ask. A query needs a few characters; it
matches the start of a word in a display name, or a whole email address, never part of
one, so typing letter by letter cannot spell out anyone's address. A suggestion carries
the name and a masked email that tells two people of the same name apart.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Self

from dmw.accounts.domain.values import EMAIL_ADDRESS_MAXIMUM_LENGTH, EmailAddress
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.accounts.domain.values import DisplayName
    from dmw.kernel.ids import UserId

MINIMUM_QUERY_CHARACTERS: Final = 3
MAXIMUM_SUGGESTIONS: Final = 8
_EMAIL_MASK: Final = "…"


@dataclass(frozen=True, slots=True)
class SuggestionQuery:
    """What was typed, trimmed, with runs of whitespace as one space."""

    text: str

    @classmethod
    def parse(cls, typed: str) -> Self | None:
        """`None` for a query too short to suggest anyone, or longer than any name or
        address it could match (an address is the longer)."""
        text = " ".join(typed.split())
        if not MINIMUM_QUERY_CHARACTERS <= len(text) <= EMAIL_ADDRESS_MAXIMUM_LENGTH:
            return None
        return cls(text)

    @property
    def name_word_pattern(self) -> str:
        """A case-insensitive regular expression for display names with a word that starts
        with the query."""
        return rf"(^|\s){re.escape(self.text)}"

    @property
    def whole_email(self) -> EmailAddress | None:
        """The query as an email address, if it is one."""
        try:
            return EmailAddress.parse(self.text)
        except DmwError:
            return None


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountSuggestion:
    user_id: UserId
    display_name: DisplayName
    email_hint: str
    """The address's first character and its domain: `l…@example.org`."""


def email_hint(email: EmailAddress) -> str:
    local_part, _, domain = email.normalised.rpartition("@")
    return f"{local_part[0]}{_EMAIL_MASK}@{domain}"
