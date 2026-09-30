from __future__ import annotations

from datetime import UTC, datetime, timedelta
from dataclasses import dataclass
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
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


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["anthropic", "openai"])
async def test_dispatch_delegates_profile_and_completion_to_gta(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, provider: str,
) -> None:
    errors = ModuleType("gta.completion.errors")
    class ProviderError(Exception):
        pass
    for name in ("AuthenticationError", "InvalidRequestError", "UnavailableError", "ProviderCleanupError"):
        setattr(errors, name, type(name, (ProviderError,), {}))
    errors.GTAProviderError = ProviderError  # type: ignore[attr-defined]
    local = ModuleType("gta.completion.local")
    models = ModuleType("gta.completion.models")

    @dataclass(frozen=True)
    class Profile:
        state_home: Path
        native_executable: Path | None = None

    native = tmp_path / "codex.exe"
    closed = []
    called = []

    class Adapter:
        async def complete(self, request, *, credentials):
            called.append(request)
            assert credentials is None
            return SimpleNamespace(to_dict=lambda: {"model": "actual-model", "message": "synthetic"})

        async def close(self):
            closed.append(True)

    def factory(selected_provider, *, codex_profile):
        assert selected_provider == provider
        assert codex_profile == Profile(tmp_path, native)
        return Adapter()

    def parse(data):
        return SimpleNamespace(**data)

    local.CodexLocalProfile = Profile  # type: ignore[attr-defined]
    local.local_completion_adapter = factory  # type: ignore[attr-defined]
    models.request_from_dict = parse  # type: ignore[attr-defined]
    for name, module in [("errors", errors), ("local", local), ("models", models)]:
        monkeypatch.setitem(sys.modules, "gta.completion." + name, module)
    dispatch = parse_dispatch({"version": 1, "type": "complete", "request_id": uuid4().hex,
                               "expires_at": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
                               "request": {"provider": provider, "connection_mode": "local", "max_output_tokens": None}})
    result = await run_dispatch(dispatch, codex_home=tmp_path, codex_native_executable=native)
    assert result["type"] == "result"
    assert result["response"]["model"] == "actual-model"
    assert called[0].max_output_tokens is None
    assert closed == [True]

    def blocked_factory(selected_provider, *, codex_profile):
        raise errors.InvalidRequestError("private provider restriction detail")  # type: ignore[attr-defined]
    local.local_completion_adapter = blocked_factory  # type: ignore[attr-defined]
    result = await run_dispatch(dispatch, codex_home=tmp_path, codex_native_executable=native)
    assert result["error_code"] == "capability_blocked"
    assert len(called) == 1
    assert "private" not in str(result)
