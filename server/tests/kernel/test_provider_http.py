"""A provider that does not answer in time is named as such, not as a wrong answer."""

from __future__ import annotations

import socket
import threading

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.provider_http import NoAnswer, OutwardRequest, ProviderHttp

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


async def test_every_outward_request_names_dmw_and_a_body_past_its_bound_is_no_answer() -> None:
    # Spec (X-H1): the kernel owns the user agent, and a body past the caller's bound is no
    # usable answer, never a silently cut one (a cut graph would read back as a wrong digest).
    with socket.create_server(("127.0.0.1", 0)) as listener:
        received: list[bytes] = []

        def answer_six_bytes() -> None:
            connection = listener.accept()[0]
            with connection:
                received.append(connection.recv(65536))
                connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 6\r\n\r\nsix by")

        answering = threading.Thread(target=answer_six_bytes, daemon=True)
        answering.start()
        http = ProviderHttp(provider="A store", timeout_seconds=5, response_limit_bytes=5)
        answer = await http.exchange(
            OutwardRequest("GET", f"http://127.0.0.1:{listener.getsockname()[1]}/graph")
        )
        answering.join(timeout=5)

    assert answer == NoAnswer("ResponseTooLarge", timed_out=False)
    assert b"\r\nUser-Agent: DMW\r\n" in received[0]
