"""Strongly typed identifiers.

Every kind of record gets its own identifier type (`UserId`, `ProjectId`, ...). Two kinds
never compare equal, even with the same value, and mypy keeps them apart.

**Format: UUIDv7 (RFC 9562), not ULID.** Reasons:
- It is a standard. Its canonical text form (lowercase, hyphenated) is understood by every
  tool, database and language without a library.
- MongoDB stores it natively as a 16-byte BSON UUID (binary subtype 4), which indexes well.
- The leading 48 bits are a Unix timestamp in milliseconds, so new identifiers sort after
  older ones and B-tree inserts stay local.
- Python 3.14 adds `uuid.uuid7()` with the same generation method as `_Uuid7Generator`
  below; once DMW moves to 3.14 the generator is replaced by the standard library.
ULID offers the same ordering but needs a third-party library and a non-standard text
form, and MongoDB would store it as a string.
"""

from __future__ import annotations

import secrets
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Final, Self, final, override

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

_UUID_VERSION_7: Final = 7
_COUNTER_BITS: Final = 42
_COUNTER_MAXIMUM: Final = (1 << _COUNTER_BITS) - 1
_COUNTER_SEED_BITS: Final = _COUNTER_BITS - 1
"""A fresh counter starts below 2**41, leaving at least 2**41 increments per millisecond."""
_TIMESTAMP_BITS: Final = 48
_TRAILING_RANDOM_BITS: Final = 32


class _Uuid7Generator:
    """Generates UUIDv7 values that strictly increase within this process.

    RFC 9562 §6.2 Method 1 (fixed-length dedicated counter), laid out as CPython 3.14's
    `uuid.uuid7()`: 48-bit millisecond timestamp, version, 12 counter bits, variant,
    30 counter bits, 32 random bits. The counter is reseeded randomly each new millisecond
    and incremented otherwise. If the clock stands still or goes backwards, the previous
    timestamp is reused and the counter keeps the order.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last_timestamp_milliseconds = -1
        self._counter = 0

    def next_uuid(self) -> uuid.UUID:
        with self._lock:
            current_timestamp_milliseconds = time.time_ns() // 1_000_000
            if current_timestamp_milliseconds > self._last_timestamp_milliseconds:
                self._last_timestamp_milliseconds = current_timestamp_milliseconds
                self._counter = secrets.randbits(_COUNTER_SEED_BITS)
            else:
                self._counter += 1
                if self._counter > _COUNTER_MAXIMUM:
                    self._last_timestamp_milliseconds += 1
                    self._counter = secrets.randbits(_COUNTER_SEED_BITS)
            timestamp_milliseconds = self._last_timestamp_milliseconds
            counter = self._counter

        timestamp_field = timestamp_milliseconds & ((1 << _TIMESTAMP_BITS) - 1)
        counter_high_12_bits = counter >> 30
        counter_low_30_bits = counter & ((1 << 30) - 1)
        trailing_random = secrets.randbits(_TRAILING_RANDOM_BITS)
        value = (
            (timestamp_field << 80)
            | (_UUID_VERSION_7 << 76)
            | (counter_high_12_bits << 64)
            | (0b10 << 62)  # RFC 9562 variant
            | (counter_low_30_bits << 32)
            | trailing_random
        )
        return uuid.UUID(int=value)


_GENERATOR: Final = _Uuid7Generator()


def generate_uuid7() -> uuid.UUID:
    """A UUIDv7 that is no record's identifier, such as a protocol message ID."""
    return _GENERATOR.next_uuid()


@dataclass(frozen=True, slots=True)
class TypedIdentifier:
    """Base of all identifier kinds: a UUIDv7 with one canonical text form.

    Subclasses add nothing but their name. Equality includes the kind, so
    `UserId(x) != ProjectId(x)`.
    """

    value: uuid.UUID

    def __post_init__(self) -> None:
        if self.value.version != _UUID_VERSION_7 or self.value.variant != uuid.RFC_4122:
            raise DmwError(
                ErrorCode.INVALID_IDENTIFIER,
                f"A {type(self).__name__} must be a UUID version 7.",
                details={"identifier_kind": type(self).__name__},
            )

    @classmethod
    def generate(cls) -> Self:
        """A new identifier, greater than every identifier generated before in this process."""
        return cls(_GENERATOR.next_uuid())

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse the canonical form only: 36 lowercase characters with hyphens.

        Other spellings that `uuid.UUID` accepts (uppercase, braces, `urn:uuid:`, no
        hyphens) are rejected, so every identifier has exactly one text form.
        """
        try:
            parsed = uuid.UUID(text)
        except ValueError as error:
            raise DmwError(
                ErrorCode.INVALID_IDENTIFIER,
                f"A {cls.__name__} must be a UUID in canonical form.",
                details={"identifier_kind": cls.__name__},
                cause=error,
            ) from error
        if str(parsed) != text:
            raise DmwError(
                ErrorCode.INVALID_IDENTIFIER,
                f"A {cls.__name__} must be written in canonical form: lowercase, with hyphens.",
                details={"identifier_kind": cls.__name__},
            )
        return cls(parsed)

    @override
    def __str__(self) -> str:
        return str(self.value)


@final
class UserId(TypedIdentifier):
    __slots__ = ()


@final
class ProjectId(TypedIdentifier):
    __slots__ = ()


@final
class ThreadId(TypedIdentifier):
    __slots__ = ()


@final
class ItemId(TypedIdentifier):
    """A versioned item in project content: a document, ontology module, shape, prompt..."""

    __slots__ = ()


@final
class CollectionId(TypedIdentifier):
    """A versioned collection: one Git repository, such as a corpus or a project's content."""

    __slots__ = ()


@final
class ChangeSetId(TypedIdentifier):
    """A change set: one proposal branch in a collection, reviewed and merged as a whole."""

    __slots__ = ()


@final
class TurnId(TypedIdentifier):
    """One unit of agent work in a Thread: a reply or a step (threads.md T-4)."""

    __slots__ = ()


@final
class AgentSessionKey(TypedIdentifier):
    """DMW's key for one agent session on a connector; the connector maps it to the
    agent's own session ID (threads.md T-5)."""

    __slots__ = ()


@final
class ConnectorId(TypedIdentifier):
    """One paired connector device of one user (ADR-0009)."""

    __slots__ = ()


@final
class HostOfferId(TypedIdentifier):
    """A pending hand-off of a Thread's host role (threads.md T-9)."""

    __slots__ = ()


@final
class BatchId(TypedIdentifier):
    """One batch run: a Workflow over many documents or segments (FR-WF-5)."""

    __slots__ = ()


@final
class MemoryId(TypedIdentifier):
    """A memory: a note and the Thread passages it rests on (memory.md MEM-1)."""

    __slots__ = ()


@final
class RequestId(TypedIdentifier):
    """One HTTP request. It correlates the response, problem details and every log line."""

    __slots__ = ()
