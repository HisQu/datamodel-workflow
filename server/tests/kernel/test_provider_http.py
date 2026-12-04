"""A provider that does not answer in time is named as such, not as a wrong answer."""

from __future__ import annotations

import socket
import threading
from typing import Final

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.provider_http import NoAnswer, OutwardRequest, ProviderHttp, ProviderResponse

pytestmark = pytest.mark.asyncio


@pytest.mark.parametrize(
    "sent",
    [
        b"",
        b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n",
        b"HTTP/1.1 404 Not Found\r\nContent-Length: 100\r\n\r\n",
    ],
    ids=["silent", "ok_body_stalls", "error_body_stalls"],
)
async def test_a_provider_that_does_not_answer_in_time_is_refused_as_a_timeout(sent: bytes) -> None:
    # Spec (live, 30 Nov; Sol round 4): GitHub's own 20 s per call ended as "did not answer as
    # expected"; the cause stays at the boundary, so the Cloud check can say it took too long
    # (reason `timeout`), whether nothing came, or the headers came and the body stalled,
    # a refusal's body as well as an answer's.
    with socket.create_server(("127.0.0.1", 0)) as listener:
        accepted: list[socket.socket] = []

        def answer_then_stall() -> None:
            connection = listener.accept()[0]
            accepted.append(connection)
            connection.recv(65536)
            connection.sendall(sent)

        stalling = threading.Thread(target=answer_then_stall, daemon=True)
        stalling.start()
        http = ProviderHttp(provider="GitHub", timeout_seconds=1)
        try:
            with pytest.raises(DmwError) as raised:
                await http.send(
                    "GET", f"http://127.0.0.1:{listener.getsockname()[1]}/repos/a/b", headers={}
                )
        finally:
            stalling.join(timeout=5)
            for connection in accepted:
                connection.close()

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details == {"provider": "GitHub", "reason": "timeout", "limit_seconds": 1}


async def test_a_providers_refusal_comes_back_as_its_status_and_body() -> None:
    # Spec: any HTTP status is an answer the adapter reads (ProviderHttp.send); no answer raises.
    with socket.create_server(("127.0.0.1", 0)) as listener:

        def refuse() -> None:
            connection = listener.accept()[0]
            with connection:
                connection.recv(65536)
                connection.sendall(b"HTTP/1.1 404 Not Found\r\nContent-Length: 2\r\n\r\nno")

        refusing = threading.Thread(target=refuse, daemon=True)
        refusing.start()
        response = await ProviderHttp(provider="GitHub", timeout_seconds=5).send(
            "GET", f"http://127.0.0.1:{listener.getsockname()[1]}/repos/a/b", headers={}
        )
        refusing.join(timeout=5)

    assert (response.status, response.body) == (404, b"no")


async def _answer_once(
    sent: bytes, *, limit: int = 1024
) -> tuple[ProviderResponse | NoAnswer, bytes]:
    """One exchange with a loopback stand-in that answers `sent` and closes."""
    with socket.create_server(("127.0.0.1", 0)) as listener:
        received: list[bytes] = []

        def answer() -> None:
            connection = listener.accept()[0]
            with connection:
                received.append(connection.recv(65536))
                connection.sendall(sent)

        answering = threading.Thread(target=answer, daemon=True)
        answering.start()
        http = ProviderHttp(provider="A store", timeout_seconds=5, response_limit_bytes=limit)
        outcome = await http.exchange(
            OutwardRequest("GET", f"http://127.0.0.1:{listener.getsockname()[1]}/graph")
        )
        answering.join(timeout=5)
    return outcome, received[0]


async def test_every_outward_request_names_dmw_and_a_body_past_its_bound_is_not_cut() -> None:
    # Spec (X-H1): the kernel owns the user agent, and a body past the caller's bound is no
    # usable body, never a silently cut one; the status still stands.
    outcome, received = await _answer_once(
        b"HTTP/1.1 200 OK\r\nContent-Length: 6\r\n\r\nsix by", limit=5
    )

    assert outcome == ProviderResponse(200, b"", NoAnswer("ResponseTooLarge", timed_out=False))
    assert b"\r\nUser-Agent: DMW\r\n" in received


NOT_WHOLE: Final = NoAnswer("IncompleteRead", timed_out=False)


@pytest.mark.parametrize(
    ("answer", "outcome"),
    [
        # Whole: by length with nothing left, chunked to its last chunk, or until the close
        # with no length declared.
        (b"200 OK\r\nContent-Length: 4\r\n\r\nfour", ProviderResponse(200, b"four")),
        (
            b"200 OK\r\nTransfer-Encoding: chunked\r\n\r\n4\r\nfour\r\n0\r\n\r\n",
            ProviderResponse(200, b"four"),
        ),
        (b"200 OK\r\nConnection: close\r\n\r\nfour", ProviderResponse(200, b"four")),
        # Not whole: by length with bytes left, for an answer and a refusal, whatever spacing
        # http.client accepts in the length (review round 1, fix check 1).
        (b"200 OK\r\nContent-Length: 10\r\n\r\nfour", ProviderResponse(200, b"", NOT_WHOLE)),
        (b"200 OK\r\nContent-Length: 10 \r\n\r\nfour", ProviderResponse(200, b"", NOT_WHOLE)),
        (
            b"404 Not Found\r\nContent-Length: 10\r\n\r\nfour",
            ProviderResponse(404, b"", NOT_WHOLE),
        ),
        # Not whole: a chunked body that breaks off.
        (
            b"200 OK\r\nTransfer-Encoding: chunked\r\n\r\n9\r\nfour",
            ProviderResponse(200, b"", NOT_WHOLE),
        ),
        # Not whole: until the close although a length was declared that http.client could
        # not use, chunked look-alikes included (fix check 2 and its restart).
        (b"200 OK\r\nContent-Length: 10, 10\r\n\r\nfour", ProviderResponse(200, b"", NOT_WHOLE)),
        (b"200 OK\r\nContent-Length: ten\r\n\r\nfour", ProviderResponse(200, b"", NOT_WHOLE)),
        (
            b"200 OK\r\nContent-Length: ten\r\nTransfer-Encoding: x-chunked\r\n\r\nfour",
            ProviderResponse(200, b"", NOT_WHOLE),
        ),
        (
            b"200 OK\r\nContent-Length: ten\r\nTransfer-Encoding: chunked \r\n\r\nfour",
            ProviderResponse(200, b"", NOT_WHOLE),
        ),
    ],
    ids=[
        "whole_by_length",
        "whole_chunked",
        "whole_until_close",
        "short_by_length",
        "short_length_with_space",
        "short_refusal",
        "chunked_breaks_off",
        "list_length",
        "word_length",
        "chunked_look_alike",
        "chunked_with_space",
    ],
)
async def test_only_a_body_that_ended_where_its_framing_says_is_whole(
    answer: bytes, outcome: ProviderResponse
) -> None:
    # Spec: the whole-answer contract (X-H1, its review rounds): a graph cut short by a
    # closed connection never reads back as the shorter graph, and the status always stands.
    got, _ = await _answer_once(b"HTTP/1.1 " + answer)

    assert got == outcome


async def test_a_header_that_cannot_be_sent_is_no_answer_and_never_quoted() -> None:
    # Spec: credentials never reach an error or a log. Python refuses a header value with a
    # line break in an error that quotes it, such as a pasted key with a newline.
    secret = "fictional-key\nsecond-line"  # noqa: S105 - fictional
    request = OutwardRequest("GET", "http://127.0.0.1:9/", {"Authorization": f"Bearer {secret}"})

    outcome = await ProviderHttp(provider="A store", timeout_seconds=1).exchange(request)

    assert outcome == NoAnswer("ValueError", timed_out=False)
    assert "fictional-key" not in repr(request)
