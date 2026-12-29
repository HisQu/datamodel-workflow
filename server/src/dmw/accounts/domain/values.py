"""Validated values: email addresses, names and item kind names.

Each value checks itself on construction, so a stored or parsed value is always valid.
A rejected value raises `INVALID_VALUE` naming the field and the rule broken, never the
value itself: it may be personal data.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final, Self, override

from dmw.kernel.errors import DmwError, ErrorCode

EMAIL_ADDRESS_MAXIMUM_LENGTH: Final = 254
"""RFC 5321's limit for a forward path."""
DISPLAY_NAME_MAXIMUM_LENGTH: Final = 100
PROJECT_NAME_MAXIMUM_LENGTH: Final = 200

_EMAIL_ADDRESS_PATTERN: Final = re.compile(r"[^@\s]+@[^@\s]+")
"""One `@` with something on each side and no whitespace. Deliverability is the invitee's
proof, not a pattern's: an address that receives the invitation is good enough."""
_ITEM_KIND_NAME_PATTERN: Final = re.compile(r"[a-z][a-z0-9_]{0,62}")


def invalid_value(*, field: str, rule: str, message: str, limit: int | None = None) -> DmwError:
    """`limit`: the bound a length rule names, as a number beside the rule, so that a client words
    it in the reader's language."""
    bound = {} if limit is None else {"limit": limit}
    return DmwError(
        ErrorCode.INVALID_VALUE, message, details={"field": field, "rule": rule, **bound}
    )


REASON_MAXIMUM_LENGTH: Final = 500
"""A reason someone gives for a decision: a companion proposal's review, a rule change."""


def checked_reason(reason: str) -> str:
    """The reason, trimmed; `invalid_value` when empty or longer than the maximum."""
    text = reason.strip()
    if not 0 < len(text) <= REASON_MAXIMUM_LENGTH:
        raise invalid_value(
            field="reason",
            rule="length",
            message=f"A reason has 1 to {REASON_MAXIMUM_LENGTH} characters.",
        )
    return text


@dataclass(frozen=True, slots=True)
class EmailAddress:
    """An email address in normalised form: trimmed and lowercased. Two spellings of one
    address are one account."""

    normalised: str

    def __post_init__(self) -> None:
        if self.normalised != self.normalised.strip().lower():
            raise invalid_value(
                field="email", rule="normalised", message="An email address must be normalised."
            )
        if len(self.normalised) > EMAIL_ADDRESS_MAXIMUM_LENGTH:
            raise invalid_value(
                field="email",
                rule="maximum_length",
                message=f"An email address has at most {EMAIL_ADDRESS_MAXIMUM_LENGTH} characters.",
                limit=EMAIL_ADDRESS_MAXIMUM_LENGTH,
            )
        if _EMAIL_ADDRESS_PATTERN.fullmatch(self.normalised) is None:
            raise invalid_value(
                field="email",
                rule="format",
                message="An email address needs one '@' and no whitespace.",
            )

    @classmethod
    def parse(cls, text: str) -> Self:
        return cls(text.strip().lower())

    @override
    def __str__(self) -> str:
        return self.normalised


def _checked_name(text: str, *, field: str, maximum_length: int) -> str:
    if text != text.strip():
        raise invalid_value(
            field=field, rule="trimmed", message=f"The {field} must not start or end with spaces."
        )
    if not text:
        raise invalid_value(field=field, rule="required", message=f"The {field} must not be empty.")
    if len(text) > maximum_length:
        raise invalid_value(
            field=field,
            rule="maximum_length",
            message=f"The {field} has at most {maximum_length} characters.",
            limit=maximum_length,
        )
    if any(unicodedata.category(character).startswith("C") for character in text):
        raise invalid_value(
            field=field,
            rule="printable",
            message=f"The {field} must not contain control characters.",
        )
    return text


@dataclass(frozen=True, slots=True)
class DisplayName:
    """How a user is shown to others."""

    text: str

    def __post_init__(self) -> None:
        _checked_name(self.text, field="display_name", maximum_length=DISPLAY_NAME_MAXIMUM_LENGTH)

    @classmethod
    def parse(cls, text: str) -> Self:
        return cls(text.strip())

    @override
    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True, slots=True)
class ProjectName:
    text: str

    def __post_init__(self) -> None:
        _checked_name(self.text, field="name", maximum_length=PROJECT_NAME_MAXIMUM_LENGTH)

    @classmethod
    def parse(cls, text: str) -> Self:
        return cls(text.strip())

    @override
    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True, slots=True)
class ItemKindName:
    """The name of a kind of versioned item, such as `workflow` or `ontology_module`.

    Project content (module B) owns the list of kinds. Accounts stores the name for
    curator assignments and never interprets it.
    """

    name: str

    def __post_init__(self) -> None:
        if _ITEM_KIND_NAME_PATTERN.fullmatch(self.name) is None:
            raise invalid_value(
                field="item_kind",
                rule="format",
                message="An item kind is 1 to 63 characters: a lowercase letter, then lowercase "
                "letters, digits or underscores.",
            )

    @override
    def __str__(self) -> str:
        return self.name
