"""Value types of Thread entries and records: references and IDs in their kernel text
forms, checked on validation, so a stored entry holds exactly what a person reads.

Every entry model is immutable and rejects unknown fields: an entry, once written, never
changes (invariant 2), and a stored entry that does not match its schema is a defect.
"""

from __future__ import annotations

from typing import Annotated, Final

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from dmw.kernel.reference_texts import (
    CollectionVersionRefText,
    ConnectorIdText,
    HostOfferIdText,
    ProjectIdText,
    SegmentRefText,
    SessionKeyText,
    ThreadEntryRefText,
    ThreadIdText,
    TurnIdText,
    UserIdText,
    VersionRefText,
)

__all__ = [
    "KEY_NAME_PATTERN",
    "LOCAL_NAME_PATTERN",
    "CollectionVersionRefText",
    "ConnectorIdText",
    "EntryNumber",
    "HostOfferIdText",
    "KeyName",
    "LocalName",
    "ProjectIdText",
    "SegmentRefText",
    "SessionKeyText",
    "StepKey",
    "ThreadEntryRefText",
    "ThreadIdText",
    "ThreadsModel",
    "Title",
    "TurnIdText",
    "UserIdText",
    "VersionRefText",
]

KEY_NAME_PATTERN: Final = r"^[a-z][a-z0-9_]{0,62}$"
LOCAL_NAME_PATTERN: Final = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"


class ThreadsModel(BaseModel):
    """Base of every entry payload and record value of module C."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)


KeyName = Annotated[str, StringConstraints(pattern=KEY_NAME_PATTERN)]
"""A placeholder, slot, part or tool name."""
StepKey = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,62}(\.[a-z][a-z0-9_]{0,62}){0,7}$")
]
"""A step's key in the flattened Workflow: `<outer key>.<inner key>` inside sub-workflows
(processes.md P-13)."""
LocalName = Annotated[str, StringConstraints(pattern=LOCAL_NAME_PATTERN)]
"""A name on the host's PC: an agent, API route, permission profile or skill server."""
EntryNumber = Annotated[int, Field(ge=1)]
Title = Annotated[str, StringConstraints(min_length=1, max_length=200, strip_whitespace=True)]
