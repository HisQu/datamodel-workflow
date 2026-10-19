"""Value types of Thread entries and records: references and IDs in their kernel text
forms, checked on validation, so a stored entry holds exactly what a person reads.

Every entry model is immutable and rejects unknown fields: an entry, once written, never
changes (invariant 2), and a stored entry that does not match its schema is a defect.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Final

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from dmw.kernel.errors import DmwError
from dmw.kernel.ids import (
    AgentSessionKey,
    ConnectorId,
    HostOfferId,
    ProjectId,
    ThreadId,
    TurnId,
    UserId,
)
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, ThreadEntryRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

KEY_NAME_PATTERN: Final = r"^[a-z][a-z0-9_]{0,62}$"
LOCAL_NAME_PATTERN: Final = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"


class ThreadsModel(BaseModel):
    """Base of every entry payload and record value of module C."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)


def _parsed_by(parse: Callable[[str], object]) -> AfterValidator:
    def check(text: str) -> str:
        try:
            parse(text)
        except DmwError as error:
            raise ValueError(error.message) from error
        return text

    return AfterValidator(check)


UserIdText = Annotated[str, _parsed_by(UserId.parse)]
ProjectIdText = Annotated[str, _parsed_by(ProjectId.parse)]
ThreadIdText = Annotated[str, _parsed_by(ThreadId.parse)]
TurnIdText = Annotated[str, _parsed_by(TurnId.parse)]
SessionKeyText = Annotated[str, _parsed_by(AgentSessionKey.parse)]
ConnectorIdText = Annotated[str, _parsed_by(ConnectorId.parse)]
HostOfferIdText = Annotated[str, _parsed_by(HostOfferId.parse)]
VersionRefText = Annotated[str, _parsed_by(VersionRef.parse)]
"""`<item id>@<blob id>`."""
SegmentRefText = Annotated[str, _parsed_by(SegmentRef.parse)]
CollectionVersionRefText = Annotated[str, _parsed_by(CollectionVersionRef.parse)]
"""`<collection id>@<commit id>`."""
ThreadEntryRefText = Annotated[str, _parsed_by(ThreadEntryRef.parse)]
"""`<thread id>#<entry number>`."""

KeyName = Annotated[str, StringConstraints(pattern=KEY_NAME_PATTERN)]
"""A step key, placeholder, slot or tool name."""
LocalName = Annotated[str, StringConstraints(pattern=LOCAL_NAME_PATTERN)]
"""A name on the host's PC: an agent, API route, permission profile or skill server."""
EntryNumber = Annotated[int, Field(ge=1)]
Title = Annotated[str, StringConstraints(min_length=1, max_length=200, strip_whitespace=True)]
