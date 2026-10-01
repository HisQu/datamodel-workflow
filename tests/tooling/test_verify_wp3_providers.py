"""The live verifier's local guardrails; these tests never call a provider."""

from __future__ import annotations

import asyncio
import argparse
import json

import pytest

from gta.completion import (
    CompletionResponse,
    Credentials,
    Message,
    ProviderCleanupError,
    ProviderRequestTimeoutError,
    SessionState,
    ToolCall,
    Usage,
)

from scripts import verify_wp3_providers as verifier


@pytest.mark.parametrize(
    "calls",
    [
        (),
        (ToolCall(id="a", name="remove_files", arguments={"a": 2, "b": 3}),),
        (ToolCall(id="a", name="add_numbers", arguments={"a": 20, "b": 3}),),
        (ToolCall(id="a", name="add_numbers", arguments={"a": True, "b": 3}),),
        (ToolCall(id="a", name="add_numbers", arguments={"a": 2, "b": 3, "extra": 1}),),
    ],
)
def test_only_fixed_toy_tool_arguments_are_executable(calls):
    with pytest.raises(ValueError):
        verifier.checked_tool_result(calls)
    assert verifier.checked_tool_result(
        (ToolCall(id="ok", name="add_numbers", arguments={"a": 2, "b": 3}),)
    ) == ("ok", "5")


@pytest.mark.parametrize("value", ["openai", "openai=", "other=model", "openai= model"])
def test_model_selection_requires_explicit_exact_pair(value):
    with pytest.raises(argparse.ArgumentTypeError):
        verifier.parse_model(value)
    assert verifier.parse_model("openai=same-raw-id") == ("openai", "same-raw-id")
    assert verifier.parse_model("google=same-raw-id") == ("google", "same-raw-id")


@pytest.mark.parametrize("final_answer", ["5", "not 5, 15"])
def test_tool_roundtrip_replays_full_assistant_state_without_provider_io(
    monkeypatch, final_answer
):
    seen = []
    state = SessionState(
        version=1,
        provider="openai",
        model="demo",
        connection_mode="api",
        data={"output": [{"type": "reasoning", "id": "opaque"}]},
    )

    class FakeAdapter:
        def __init__(self, *, native_tools=False):
            assert native_tools is True

        async def complete(self, request, credentials):
            assert credentials.api_key == "fake"
            seen.append(request)
            if len(seen) == 1:
                return CompletionResponse(
                    message=Message(role="assistant", content="WP3_OK"),
                    usage=Usage(input_tokens=4, output_tokens=2),
                )
            if len(seen) == 2:
                return CompletionResponse(
                    message=Message(
                        role="assistant",
                        provider_state=state,
                        tool_calls=(
                            ToolCall(
                                id="call-1",
                                name="add_numbers",
                                arguments={"a": 2, "b": 3},
                            ),
                        ),
                    ),
                    usage=Usage(input_tokens=10, output_tokens=3),
                )
            return CompletionResponse(
                message=Message(role="assistant", content=final_answer),
                usage=Usage(input_tokens=14, output_tokens=2),
            )

        async def close(self):
            pass

    monkeypatch.setitem(verifier.PROVIDERS, "openai", FakeAdapter)
    if final_answer == "5":
        record = asyncio.run(
            verifier.check_model(
                "openai", "demo", Credentials(api_key="fake"), tools=True
            )
        )
        assert record["status"] == "passed"
        assert record["toy_result"] == 5
        assert record["usage"]["tool_result"]["output_tokens"] == 2
    else:
        with pytest.raises(ValueError):
            asyncio.run(
                verifier.check_model(
                    "openai", "demo", Credentials(api_key="fake"), tools=True
                )
            )
    assert len(seen) == 3
    assert seen[0].provider == seen[1].provider == seen[2].provider == "openai"
    assert seen[0].model == seen[1].model == seen[2].model == "demo"
    assert seen[2].messages[1].provider_state == state
    assert seen[2].messages[2] == Message(
        role="tool", tool_call_id="call-1", content="5"
    )


def test_report_and_errors_exclude_provider_exception_text_and_env_values(
    tmp_path, monkeypatch
):
    secret = "SUPER_SECRET_TOKEN_VALUE"
    assert (
        verifier.error_code(RuntimeError(f"SDK failed: {secret}")) == "provider_error"
    )
    assert (
        verifier.error_code(
            ProviderRequestTimeoutError(
                provider="openai",
                model="demo",
                timeout_seconds=60,
            )
        )
        == "timeout"
    )
    assert verifier.error_code(ProviderCleanupError(secret)) == "provider_cleanup"
    monkeypatch.setattr(verifier, "ROOT", tmp_path)
    monkeypatch.setattr(verifier, "revision", lambda: "abc1234")
    monkeypatch.setattr(verifier, "dirty_worktree", lambda: True)
    monkeypatch.setattr(
        verifier, "gta_metadata", lambda: {"version": "0.4.0a1", "commit_id": "a" * 40}
    )
    report_path = verifier.write_report(
        [
            {
                "provider": "openai",
                "model": "demo",
                "status": "failed",
                "error": verifier.error_code(RuntimeError(f"SDK failed: {secret}")),
            }
        ],
        selected=True,
    )
    text = report_path.read_text(encoding="utf-8")
    report = json.loads(text)
    assert report["revision"] == "abc1234"
    assert report["dirty_worktree"] is True
    assert report["gta"] == {"version": "0.4.0a1", "commit_id": "a" * 40}
    assert report["limits"]["max_attempts"] == 1
    assert report["limits"]["deadline_seconds"] == 60
    assert report["checks"][0]["error"] == "provider_error"
    assert secret not in text
