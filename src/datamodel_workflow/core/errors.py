"""Explicit domain failures; exception text is never an HTTP error contract."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, ClassVar


class InvalidRequest(RuntimeError):
    """An intentional rejection of a caller's otherwise well-formed command."""

    def __init__(
        self, public_message: str, *, code: str, issues: tuple[dict[str, Any], ...] = ()
    ) -> None:
        super().__init__(public_message)
        self.code = code
        self.public_message = public_message
        self.issues = issues


class StateConflict(InvalidRequest):
    """The command's expected state no longer matches the authoritative state."""


class ResourceNotFound(RuntimeError):
    """The requested resource does not exist in the authorized scope."""

    code: ClassVar[str] = "not_found"


class IntegrityViolation(RuntimeError):
    """Stored or frozen data no longer satisfies its owning contract."""

    code: ClassVar[str] = "integrity_violation"


@contextmanager
def stored_data_errors() -> Iterator[None]:
    """Translate codec/verifier failures only while reading trusted stored data.

    Request model validation must stay outside this boundary. The underlying
    message can contain source text, so neither retain it nor chain it.
    """
    try:
        yield
    except (ValueError, KeyError, TypeError, InvalidRequest, ResourceNotFound) as error:
        raise IntegrityViolation(
            f"Stored data could not be verified ({type(error).__name__})"
        ) from None
