"""Fencing tokens for work claimed with a lease (ADR-0026-D5).

A worker that claims work with a lease gets a token larger than every token handed out
before it. It passes the token with each effect, and the effect's owner refuses a token
smaller than the largest it has admitted. A worker whose lease ran out while it stalled
therefore cannot write after the worker that took its work over (Kleppmann, "How to do
distributed locking", 2016).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import final


@final
@dataclass(frozen=True, slots=True, order=True)
class FencingToken:
    value: int

    def is_superseded_by(self, admitted: FencingToken | None) -> bool:
        """True if the owner already admitted a newer claim than this one."""
        return admitted is not None and admitted.value > self.value
