"""The push command list and Git's refusal report (pkt-line)."""

from __future__ import annotations

import pytest

from dmw.content.git_host.pkt_line import FLUSH, parse_push_commands, refusal_report
from dmw.kernel.errors import DmwError, ErrorCode

ZERO = "0" * 40
NEW = "a" * 40


def _packet(payload: bytes) -> bytes:
    return f"{len(payload) + 4:04x}".encode() + payload


def _request(*lines: bytes) -> bytes:
    return b"".join(_packet(line) for line in lines) + FLUSH


def test_commands_and_capabilities_are_read_and_the_pack_is_left_alone() -> None:
    body = _request(
        f"{ZERO} {NEW} refs/heads/main\0report-status side-band-64k\n".encode(),
        f"{NEW} {ZERO} refs/heads/old\n".encode(),
    )

    parsed = parse_push_commands(body + b"PACK...")

    assert parsed is not None
    assert [(c.old, c.new, c.ref) for c in parsed.commands] == [
        (None, NEW, "refs/heads/main"),
        (NEW, None, "refs/heads/old"),
    ]
    assert parsed.capabilities == {"report-status", "side-band-64k"}
    assert parsed.consumed == len(body)


def test_an_incomplete_list_asks_for_more_and_a_malformed_one_is_refused() -> None:
    body = _request(f"{ZERO} {NEW} refs/heads/main\0report-status\n".encode())

    assert parse_push_commands(body[:-2]) is None
    with pytest.raises(DmwError) as error:
        parse_push_commands(_request(b"not a command\n"))
    assert error.value.code is ErrorCode.MALFORMED_REQUEST
    with pytest.raises(DmwError):
        parse_push_commands(_request(b"push-cert\0report-status\n"))


def test_the_refusal_report_names_each_ref_and_is_wrapped_for_side_band() -> None:
    commands = parse_push_commands(
        _request(
            f"{ZERO} {NEW} refs/heads/main\0report-status side-band-64k\n".encode(),
            f"{ZERO} {NEW} refs/heads/fix\n".encode(),
        )
    )
    assert commands is not None

    report = refusal_report(
        commands.commands, {"refs/heads/main": "Reviewed merge only."}, commands.capabilities
    )

    assert report.endswith(FLUSH)
    assert b"ng refs/heads/main Reviewed merge only." in report
    assert b"ng refs/heads/fix another ref in this push was refused" in report
    assert report[4:5] == b"\x01"
    plain = refusal_report(commands.commands, {}, frozenset({"report-status"}))
    assert plain.startswith(b"000eunpack ok\n")
