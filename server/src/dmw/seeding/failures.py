"""The one failure of seeding: a message for the person running the command."""

from __future__ import annotations


class SeedingFailedError(Exception):
    """Seeding stopped. The message says why and what to do; it never holds a password or
    a session token."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
