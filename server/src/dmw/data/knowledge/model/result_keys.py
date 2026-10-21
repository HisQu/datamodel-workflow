"""Knowledge result identities; output-entry identities remain unchanged."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Self, override

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.reference_texts import parsed_by
from dmw.kernel.refs import ThreadEntryRef

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId


@dataclass(frozen=True, slots=True)
class ResultKey:
    thread_id: ThreadId
    entry_number: int
    revision: int = 0

    def __post_init__(self) -> None:
        ThreadEntryRef(self.thread_id, self.entry_number)
        if self.revision < 0:
            raise DmwError(ErrorCode.INVALID_VALUE, "A revision is nonnegative.")

    @classmethod
    def parse(cls, text: str) -> Self:
        entry, separator, revision = text.partition("/r")
        source = ThreadEntryRef.parse(entry)
        if separator and (
            not revision.isdecimal() or str(int(revision)) != revision or int(revision) < 1
        ):
            raise DmwError(ErrorCode.INVALID_VALUE, "A revision counts from 1.")
        return cls(source.thread_id, source.entry_number, int(revision) if separator else 0)

    @override
    def __str__(self) -> str:
        entry = str(ThreadEntryRef(self.thread_id, self.entry_number))
        return f"{entry}/r{self.revision}" if self.revision else entry


ResultKeyText = Annotated[str, parsed_by(ResultKey.parse)]
type ResultReference = ThreadEntryRef | ResultKey
