"""The base of every stored document schema: strict in both directions.

Each module's repositories describe their stored documents as subclasses, so every module
reads and writes app records the same way. A stored document that does not match its
schema (a missing field, an unknown one, a wrong type) is an internal error, never read
past.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, ValidationError

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document


class StoredDocument(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    @classmethod
    def from_document(cls, document: Document) -> Self:
        try:
            return cls.model_validate(document)
        except ValidationError as error:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                f"A stored {cls.__name__} does not match its schema.",
                details={"schema": cls.__name__},
                cause=error,
            ) from error

    def to_document(self) -> Document:
        return self.model_dump(mode="python", by_alias=True)
