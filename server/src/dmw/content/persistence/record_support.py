"""What every content record adapter shares."""

from __future__ import annotations

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.persistence.documents import InsertOutcome


def require_inserted(outcome: InsertOutcome, resource_kind: str) -> None:
    """Raise `RESOURCE_ALREADY_EXISTS` if the insert met a duplicate key."""
    if outcome is InsertOutcome.DUPLICATE_KEY:
        raise DmwError(
            ErrorCode.RESOURCE_ALREADY_EXISTS,
            "A record with this ID already exists.",
            details={"resource_kind": resource_kind},
        )
