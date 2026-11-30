"""A provider that does not answer in time is named as such, not as a wrong answer."""

from __future__ import annotations

import socket
import threading

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.provider_http import ProviderHttp

pytestmark = pytest.mark.asyncio


async def test_a_provider_that_does_not_answer_in_time_is_refused_as_a_timeout() -> None:
    # Spec (live, 30 Nov): GitHub's own 20 s per call ended as "did not answer as expected"; the
    # cause stays at the boundary, so the Cloud check can say it took too long (reason `timeout`).
    with socket.create_server(("127.0.0.1", 0)) as listener:
        accepted: list[socket.socket] = []
        silent = threading.Thread(target=lambda: accepted.append(listener.accept()[0]), daemon=True)
        silent.start()
        http = ProviderHttp(provider="GitHub", timeout_seconds=1)
        try:
            with pytest.raises(DmwError) as raised:
                await http.send(
                    "GET", f"http://127.0.0.1:{listener.getsockname()[1]}/repos/a/b", headers={}
                )
        finally:
            silent.join(timeout=5)
            for connection in accepted:
                connection.close()

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details == {"provider": "GitHub", "reason": "timeout", "limit_seconds": 1}
