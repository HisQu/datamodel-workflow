"""What names a result module D records: an output entry, or a result key (`ResultKey`,
the kernel's reference form, so a step input can take one too)."""

from __future__ import annotations

from dmw.kernel.refs import ResultKey, ThreadEntryRef

type ResultReference = ThreadEntryRef | ResultKey
