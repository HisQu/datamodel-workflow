from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from dmw_connect.dispatch import failure, parse_dispatch, run_dispatch


def test_dispatch_rejects_unbound_or_naive_frames() -> None:
    request_id = uuid4().hex
    frame = {
        "version": 1,
        "type": "complete",
        "request_id": request_id,
        "expires_at": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
        "request": {"schema_version": 1},
    }
    dispatch = parse_dispatch(frame)
    assert dispatch.request_id == request_id
    with pytest.raises(ValueError):
        parse_dispatch({**frame, "command": "whoami"})
    with pytest.raises(ValueError):
        parse_dispatch({**frame, "expires_at": "2026-01-01T12:00:00"})
    with pytest.raises(ValueError):
        failure(request_id, "shell_error")


@pytest.mark.asyncio
async def test_expired_dispatch_never_invokes_gta() -> None:
    frame = {
        "version": 1,
        "type": "complete",
        "request_id": uuid4().hex,
        "expires_at": (datetime.now(UTC) - timedelta(seconds=1)).isoformat(),
        "request": {"schema_version": 1},
    }
    assert (await run_dispatch(parse_dispatch(frame)))[
        "error_code"
    ] == "capability_blocked"


@pytest.mark.asyncio
async def test_dispatch_rejects_nonlocal_or_malformed_request_before_adapter() -> None:
    base = {
        "version": 1,
        "type": "complete",
        "request_id": uuid4().hex,
        "expires_at": (datetime.now(UTC) + timedelta(seconds=30)).isoformat(),
    }
    unsupported = {
        "schema_version": 1,
        "provider": "openai",
        "model": "example",
        "connection_mode": "local",
        "messages": [{"role": "user", "content": "hello"}],
    }
    assert (await run_dispatch(parse_dispatch({**base, "request": unsupported})))[
        "error_code"
    ] == "capability_blocked"
    assert (
        await run_dispatch(parse_dispatch({**base, "request": {"command": "whoami"}}))
    )["error_code"] == "capability_blocked"
