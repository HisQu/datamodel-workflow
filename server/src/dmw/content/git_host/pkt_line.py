"""The small part of Git's pkt-line protocol the host reads and writes: the command list
that opens a `git-receive-pack` request, and the report DMW sends in place of Git's when
it refuses refs: before any object is received, or after Git received a ref the host would
not publish.

A request starts with pkt-lines `<old> <new> <ref>` (the first also carries `\\0` and the
client's capabilities), then a flush packet `0000`, then the pack.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

FLUSH: Final = b"0000"
_ZERO_ID: Final = "0" * 40
_COMMAND: Final = re.compile(r"^([0-9a-f]{40}) ([0-9a-f]{40}) (refs/[^\s\x00]+)$")
_MAXIMUM_PACKET: Final = 65520
_SIDE_BAND_CAPABILITIES: Final = ("side-band-64k", "side-band")


@dataclass(frozen=True, slots=True)
class PushCommand:
    old: str | None
    new: str | None
    ref: str


@dataclass(frozen=True, slots=True)
class PushCommands:
    commands: tuple[PushCommand, ...]
    capabilities: frozenset[str]
    consumed: int
    """Bytes of the request the command list took, flush packet included."""


def parse_push_commands(prefix: bytes) -> PushCommands | None:
    """The commands at the start of `prefix`, or `None` if the flush packet has not
    arrived yet. A malformed list raises `MALFORMED_REQUEST`."""
    commands: list[PushCommand] = []
    capabilities: frozenset[str] = frozenset()
    offset = 0
    while True:
        if len(prefix) < offset + 4:
            return None
        header = prefix[offset : offset + 4]
        if header == FLUSH:
            return PushCommands(tuple(commands), capabilities, offset + 4)
        try:
            length = int(header, 16)
        except ValueError as error:
            message = "A packet length is not hexadecimal."
            raise _malformed(message) from error
        if length < 5 or length > _MAXIMUM_PACKET:
            message = "A packet length is out of range."
            raise _malformed(message)
        if len(prefix) < offset + length:
            return None
        payload = prefix[offset + 4 : offset + length].rstrip(b"\n")
        offset += length
        text, _, capability_text = payload.partition(b"\0")
        line = text.decode("utf-8", errors="replace")
        if line.startswith(("shallow ", "push-cert")):
            if line.startswith("push-cert"):
                message = "Signed pushes are not supported."
                raise _malformed(message)
            continue
        found = _COMMAND.match(line)
        if found is None:
            message = "A push command is malformed."
            raise _malformed(message)
        old, new, ref = found.groups()
        commands.append(
            PushCommand(
                old=None if old == _ZERO_ID else old, new=None if new == _ZERO_ID else new, ref=ref
            )
        )
        if capability_text:
            capabilities = frozenset(capability_text.decode("utf-8", "replace").split())


def push_report(
    commands: Sequence[PushCommand], reasons: Mapping[str, str], capabilities: frozenset[str]
) -> bytes:
    """A `git-receive-pack` result written by DMW: `ng` with the reason for each ref in
    `reasons`, `ok` for the others. Wrapped in a side-band if the client asked for one."""
    lines = [_packet(b"unpack ok\n")]
    for command in commands:
        reason = reasons.get(command.ref)
        status = f"ok {command.ref}" if reason is None else f"ng {command.ref} {_one_line(reason)}"
        lines.append(_packet(f"{status}\n".encode()))
    inner = b"".join(lines) + FLUSH
    if any(name in capabilities for name in _SIDE_BAND_CAPABILITIES):
        return _packet(b"\x01" + inner) + FLUSH
    return inner


def _packet(payload: bytes) -> bytes:
    return f"{len(payload) + 4:04x}".encode() + payload


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _malformed(message: str) -> DmwError:
    return DmwError(ErrorCode.MALFORMED_REQUEST, message)
