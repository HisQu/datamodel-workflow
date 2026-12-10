"""IDs and references as text fields of Pydantic models, checked on validation.

A stored record or a definition file then holds exactly what a person reads (the kernel's
canonical text forms, `refs.py` and `ids.py`), and a malformed one is a validation error,
never stored. Every module uses these, so each form is checked in one place.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated

from pydantic import AfterValidator

from dmw.kernel.errors import DmwError
from dmw.kernel.ids import (
    AgentSessionKey,
    CollectionId,
    ConnectorId,
    HostOfferId,
    ItemId,
    ProjectId,
    ThreadId,
    TurnId,
    UserId,
)
from dmw.kernel.refs import (
    CollectionVersionRef,
    GitObjectId,
    ResultKey,
    SegmentRef,
    StatementRef,
    ThreadEntryRef,
    VersionRef,
)

if TYPE_CHECKING:
    from collections.abc import Callable


def parsed_by(parse: Callable[[str], object]) -> AfterValidator:
    """A validator that accepts text exactly when `parse` does, with its message."""

    def check(text: str) -> str:
        try:
            parse(text)
        except DmwError as error:
            raise ValueError(error.message) from error
        return text

    return AfterValidator(check)


UserIdText = Annotated[str, parsed_by(UserId.parse)]
ProjectIdText = Annotated[str, parsed_by(ProjectId.parse)]
ThreadIdText = Annotated[str, parsed_by(ThreadId.parse)]
TurnIdText = Annotated[str, parsed_by(TurnId.parse)]
ItemIdText = Annotated[str, parsed_by(ItemId.parse)]
CollectionIdText = Annotated[str, parsed_by(CollectionId.parse)]
SessionKeyText = Annotated[str, parsed_by(AgentSessionKey.parse)]
ConnectorIdText = Annotated[str, parsed_by(ConnectorId.parse)]
HostOfferIdText = Annotated[str, parsed_by(HostOfferId.parse)]
GitObjectIdText = Annotated[str, parsed_by(GitObjectId.parse)]
"""A bare Git object ID: a blob or a commit, 40 or 64 lowercase hexadecimal characters."""
VersionRefText = Annotated[str, parsed_by(VersionRef.parse)]
"""`<item id>@<blob id>`: one exact item version."""
SegmentRefText = Annotated[str, parsed_by(SegmentRef.parse)]
"""`<item id>@<blob id>#<segment path>`."""
CollectionVersionRefText = Annotated[str, parsed_by(CollectionVersionRef.parse)]
"""`<collection id>@<commit id>`."""
ThreadEntryRefText = Annotated[str, parsed_by(ThreadEntryRef.parse)]
"""`<thread id>#<entry number>`."""
ResultKeyText = Annotated[str, parsed_by(ResultKey.parse)]
"""`<thread id>#<entry number>`, with `/r<n>` for a carried revision."""
StatementRefText = Annotated[str, parsed_by(StatementRef.parse)]
"""`<result key>/statements/<number>`: one statement of an instance-data result."""
