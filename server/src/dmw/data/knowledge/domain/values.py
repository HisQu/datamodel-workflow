"""Value types of knowledge data (docs/components/knowledge-data.md): the base model and
the IDs module D issues. Extraction results need no ID of their own: the Thread entry that
holds the output names them (K-1)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Final, final

from pydantic import BaseModel, ConfigDict, StringConstraints

from dmw.kernel.ids import TypedIdentifier
from dmw.kernel.reference_texts import parsed_by

if TYPE_CHECKING:
    from datetime import datetime

KEY_NAME_PATTERN: Final = r"^[a-z][a-z0-9_]{0,62}$"
DIGEST_PATTERN: Final = r"^sha256:[0-9a-f]{64}$"


def recorded_time(moment: datetime) -> datetime:
    """`moment` as module D records it: to the millisecond. Every record store keeps that
    precision, so a record reads back equal to the one its service returned."""
    return moment.replace(microsecond=moment.microsecond // 1000 * 1000)


class KnowledgeModel(BaseModel):
    """Base of every value and record of knowledge data: immutable, unknown fields are
    errors, so a stored record that does not match its schema is a defect."""

    model_config = ConfigDict(frozen=True, extra="forbid", use_attribute_docstrings=True)


@final
class DatasetId(TypedIdentifier):
    __slots__ = ()


@final
class CurationDecisionId(TypedIdentifier):
    __slots__ = ()


@final
class ExportId(TypedIdentifier):
    __slots__ = ()


DatasetIdText = Annotated[str, parsed_by(DatasetId.parse)]
CurationDecisionIdText = Annotated[str, parsed_by(CurationDecisionId.parse)]
ExportIdText = Annotated[str, parsed_by(ExportId.parse)]
BulkKey = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:-]{1,100}$")]
"""The key a client sends with a request that decides several results together, as every
request key it sends (#100)."""
KeyName = Annotated[str, StringConstraints(pattern=KEY_NAME_PATTERN)]
Digest = Annotated[str, StringConstraints(pattern=DIGEST_PATTERN)]
"""`sha256:` and 64 lowercase hexadecimal characters."""
ShortText = Annotated[str, StringConstraints(min_length=1, max_length=200)]


@final
class PublicationId(TypedIdentifier):
    """A ResearchSpace publication (K-13)."""

    __slots__ = ()


PublicationIdText = Annotated[str, parsed_by(PublicationId.parse)]
