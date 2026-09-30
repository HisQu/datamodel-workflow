from __future__ import annotations

import builtins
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
@pytest.mark.parametrize("provider", ["openai", "google"])
async def test_dispatch_rejects_unconfigured_or_malformed_request_before_adapter(provider: str) -> None:
    base = {
        "version": 1,
        "type": "complete",
        "request_id": uuid4().hex,
        "expires_at": (datetime.now(UTC) + timedelta(seconds=30)).isoformat(),
    }
    unsupported = {
        "schema_version": 1,
        "provider": provider,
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
@pytest.mark.parametrize("provider", ["anthropic", "openai", "google"])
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

    @dataclass(frozen=True)
    class GeminiProfile:
        state_home: Path
        cli_bundle: Path
        node_executable: Path

    native = tmp_path / "codex.exe"
    gemini_home = tmp_path / "gemini"
    bundle, node = tmp_path / "bundle" / "gemini.js", tmp_path / "node.exe"
    closed = []
    called = []

    class Adapter:
        async def complete(self, request, *, credentials):
            called.append(request)
            assert credentials is None
            return SimpleNamespace(to_dict=lambda: {"model": "actual-model", "message": "synthetic"})

        async def close(self):
            closed.append(True)

    def factory(selected_provider, *, codex_profile, gemini_profile):
        assert selected_provider == provider
        assert codex_profile == Profile(tmp_path, native)
        assert gemini_profile == GeminiProfile(gemini_home, bundle, node)
        return Adapter()

    def parse(data):
        return SimpleNamespace(**data)

    local.CodexLocalProfile = Profile  # type: ignore[attr-defined]
    local.GeminiLocalProfile = GeminiProfile  # type: ignore[attr-defined]
    local.local_completion_adapter = factory  # type: ignore[attr-defined]
    models.request_from_dict = parse  # type: ignore[attr-defined]
    for name, module in [("errors", errors), ("local", local), ("models", models)]:
        monkeypatch.setitem(sys.modules, "gta.completion." + name, module)
    dispatch = parse_dispatch({"version": 1, "type": "complete", "request_id": uuid4().hex,
                               "expires_at": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
                               "request": {"provider": provider, "connection_mode": "local", "max_output_tokens": None}})
    profile_options = dict(codex_home=tmp_path, codex_native_executable=native,
                           gemini_home=gemini_home, gemini_cli_bundle=bundle, gemini_node_executable=node)
    result = await run_dispatch(dispatch, **profile_options)
    assert result["type"] == "result"
    assert result["response"]["model"] == "actual-model"
    assert called[0].max_output_tokens is None
    assert closed == [True]

    def blocked_factory(selected_provider, *, codex_profile, gemini_profile):
        raise errors.InvalidRequestError("private provider restriction detail")  # type: ignore[attr-defined]
    local.local_completion_adapter = blocked_factory  # type: ignore[attr-defined]
    result = await run_dispatch(dispatch, **profile_options)
    assert result["error_code"] == "capability_blocked"
    assert len(called) == 1
    assert "private" not in str(result)

    local.local_completion_adapter = factory  # type: ignore[attr-defined]
    for error_name, code in (
        ("AuthenticationError", "authentication_required"),
        ("UnavailableError", "capability_blocked"),
        ("ProviderCleanupError", "outcome_unknown"),
        ("GTAProviderError", "provider_failed"),
    ):
        async def rejected_complete(self, request, *, credentials):
            raise getattr(errors, error_name)("private provider failure")

        monkeypatch.setattr(Adapter, "complete", rejected_complete)
        result = await run_dispatch(dispatch, **profile_options)
        assert result["error_code"] == code
        assert "private" not in str(result)
    assert closed == [True] * 5


@pytest.mark.asyncio
async def test_gemini_path_validation_remains_at_gta_boundary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    local = pytest.importorskip("gta.completion.local")

    def unexpected(*args, **kwargs):
        raise AssertionError("GTA profile validation must precede adapter construction")

    monkeypatch.setattr(local, "local_completion_adapter", unexpected)
    dispatch = parse_dispatch({
        "version": 1, "type": "complete", "request_id": uuid4().hex,
        "expires_at": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
        "request": {"schema_version": 1, "provider": "google", "model": "example",
                    "connection_mode": "local", "messages": [{"role": "user", "content": "hello"}]},
    })
    assert (await run_dispatch(
        dispatch, gemini_home=Path("relative"), gemini_cli_bundle=tmp_path / "gemini.js",
        gemini_node_executable=tmp_path / "node.exe",
    ))["error_code"] == "capability_blocked"


@pytest.mark.asyncio
@pytest.mark.parametrize("present", [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, 0, 1), (0, 1, 1)])
async def test_partial_gemini_configuration_blocks_before_gta_import(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, present: tuple[int, int, int],
) -> None:
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name.startswith("gta"):
            raise AssertionError("Incomplete local configuration must not import GTA")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    dispatch = parse_dispatch({
        "version": 1, "type": "complete", "request_id": uuid4().hex,
        "expires_at": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
        "request": {"provider": "google", "connection_mode": "local"},
    })
    assert (await run_dispatch(
        dispatch,
        gemini_home=tmp_path if present[0] else None,
        gemini_cli_bundle=tmp_path / "gemini.js" if present[1] else None,
        gemini_node_executable=tmp_path / "node.exe" if present[2] else None,
    ))["error_code"] == "capability_blocked"
