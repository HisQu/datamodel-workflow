"""Run bounded completion checks against configured API providers.

With no --model, only model-list endpoints are queried. Credentials are read
from the named env file and passed directly to GTA, never installed in os.environ.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, UTC
from importlib import metadata
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Protocol
from collections.abc import Mapping

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from datamodel_workflow.generation.credentials import installation_credentials  # noqa: E402
from gta.capabilities import ProviderType, list_registered_model_capabilities  # noqa: E402
from gta.completion import (  # noqa: E402
    AuthenticationError,
    CompletionRequest,
    CompletionResponse,
    CompletionService,
    CompletionAdapter,
    Credentials,
    ContextTooLongError,
    InvalidRequestError,
    Message,
    ProviderCleanupError,
    ProviderRequestTimeoutError,
    RateLimitedError,
    RetryPolicy,
    ToolCall,
    ToolDefinition,
    UnavailableError,
)
from gta.completion.providers import (  # noqa: E402
    AnthropicAdapter,
    GeminiAdapter,
    KISSKIAdapter,
    OpenAIAdapter,
)


class AdapterFactory(Protocol):
    def __call__(self, *, native_tools: bool) -> CompletionAdapter: ...


PROVIDERS: dict[ProviderType, AdapterFactory] = {
    "openai": OpenAIAdapter,
    "google": GeminiAdapter,
    "anthropic": AnthropicAdapter,
    "kisski": KISSKIAdapter,
}
TOOL = ToolDefinition(
    name="add_numbers",
    description="Add two small integers.",
    parameters={
        "type": "object",
        "properties": {
            "a": {"type": "integer"},
            "b": {"type": "integer"},
        },
        "required": ["a", "b"],
        "additionalProperties": False,
    },
)
TOOL_PROMPT = "Call add_numbers with a=2 and b=3. After the tool result, answer with exactly 5 and no other text."
TEXT_PROMPT = "Reply with exactly WP3_OK and no other text."
DEADLINE_SECONDS = 60
TEXT_MAX_OUTPUT_TOKENS = 128
TOOL_MAX_OUTPUT_TOKENS = 512


def parse_model(value: str) -> tuple[ProviderType, str]:
    provider, separator, model = value.partition("=")
    if (
        not separator
        or provider not in PROVIDERS
        or not model
        or model != model.strip()
    ):
        raise argparse.ArgumentTypeError(
            "Use --model provider=exactRawId with a supported provider."
        )
    return provider, model


def checked_tool_result(calls: tuple[ToolCall, ...]) -> tuple[str, str]:
    """Execute only the fixed toy operation after exact argument validation."""
    if len(calls) != 1:
        raise ValueError("Expected exactly one add_numbers call.")
    call = calls[0]
    if call.name != "add_numbers" or call.arguments != {"a": 2, "b": 3}:
        raise ValueError("Unexpected tool name or arguments.")
    if any(type(call.arguments[key]) is not int for key in ("a", "b")):
        raise ValueError("Tool arguments must be integers.")
    return call.id, "5"


def error_code(error: BaseException) -> str:
    """Use a fixed vocabulary so provider messages and secrets cannot reach reports."""
    if isinstance(error, AuthenticationError):
        return "authentication"
    if isinstance(error, RateLimitedError):
        return "rate_limited"
    if isinstance(error, ContextTooLongError):
        return "context_too_long"
    if isinstance(error, ProviderRequestTimeoutError):
        return "timeout"
    if isinstance(error, ProviderCleanupError):
        return "provider_cleanup"
    if isinstance(error, InvalidRequestError):
        return "invalid_request"
    if isinstance(error, (UnavailableError, ConnectionError)):
        return "unavailable"
    if isinstance(error, (TimeoutError, asyncio.TimeoutError)):
        return "timeout"
    if isinstance(error, ValueError):
        return "invalid_result"
    return "provider_error"


def usage_record(response: CompletionResponse) -> dict[str, int | None]:
    return response.usage.model_dump()


async def check_model(
    provider: ProviderType, model: str, credentials: Credentials, *, tools: bool
) -> dict[str, Any]:
    adapter = PROVIDERS[provider](native_tools=tools and provider != "kisski")
    policy = RetryPolicy(max_attempts=1, timeout_seconds=DEADLINE_SECONDS)
    async with CompletionService(adapter, policy=policy) as service:
        async with asyncio.timeout(DEADLINE_SECONDS):
            text_request = CompletionRequest(
                provider=provider,
                model=model,
                messages=(Message(role="user", content=TEXT_PROMPT),),
                max_output_tokens=TEXT_MAX_OUTPUT_TOKENS,
            )
            text_response = await service.complete(text_request, credentials)
            if (text_response.message.content or "").strip() != "WP3_OK":
                raise ValueError("Unexpected text answer.")
            usage = {"text": usage_record(text_response)}
            record: dict[str, Any] = {
                "provider": provider,
                "model": model,
                "mode": "text",
                "status": "passed",
                "usage": usage,
            }
            if not tools:
                return record
            messages = (Message(role="user", content=TOOL_PROMPT),)
            request = CompletionRequest(
                provider=provider,
                model=model,
                messages=messages,
                tools=(TOOL,),
                tool_mode="emulated" if provider == "kisski" else "native",
                max_output_tokens=TOOL_MAX_OUTPUT_TOKENS,
            )
            first = await service.complete(request, credentials)
            call_id, result = checked_tool_result(first.message.tool_calls)
            continuation = request.model_copy(
                update={
                    "messages": (
                        *messages,
                        first.message,
                        Message(role="tool", tool_call_id=call_id, content=result),
                    ),
                    "session": first.session,
                }
            )
            second = await service.complete(continuation, credentials)
            if (
                second.message.tool_calls
                or (second.message.content or "").strip() != "5"
            ):
                raise ValueError("Tool result was not acknowledged.")
            record["mode"] = (
                "text_and_emulated_tools"
                if provider == "kisski"
                else "text_and_native_tools"
            )
            usage["tool_request"] = usage_record(first)
            usage["tool_result"] = usage_record(second)
            record["toy_result"] = 5
            return record


async def list_models(
    credentials: Mapping[ProviderType, Credentials],
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for provider in PROVIDERS:
        if provider not in credentials:
            continue
        try:
            async with asyncio.timeout(DEADLINE_SECONDS):
                capabilities = await list_registered_model_capabilities(
                    credentials_by_provider={provider: credentials[provider]},
                    prefer_live=False,
                )
            records.append(
                {
                    "provider": provider,
                    "status": "listed",
                    "models": sorted(
                        c.model_name for c in capabilities if c.provider == provider
                    ),
                }
            )
        except Exception as error:
            records.append(
                {"provider": provider, "status": "failed", "error": error_code(error)}
            )
    return records


def revision() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "--short=12", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    value = result.stdout.strip()
    return (
        value
        if result.returncode == 0 and re.fullmatch(r"[0-9a-f]{7,12}", value)
        else None
    )


def dirty_worktree() -> bool | None:
    result = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(result.stdout.strip()) if result.returncode == 0 else None


def gta_metadata() -> dict[str, str | None]:
    try:
        package = metadata.distribution("gta")
    except metadata.PackageNotFoundError:
        return {"version": None, "commit_id": None}
    try:
        direct_url = json.loads(package.read_text("direct_url.json") or "{}")
    except (ValueError, TypeError):
        direct_url = {}
    vcs_info = direct_url.get("vcs_info") if isinstance(direct_url, dict) else None
    value = vcs_info.get("commit_id") if isinstance(vcs_info, dict) else None
    commit_id = (
        value
        if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{40}", value)
        else None
    )
    return {"version": package.version, "commit_id": commit_id}


def write_report(records: list[dict[str, Any]], *, selected: bool) -> Path:
    now = datetime.now(UTC)
    directory = ROOT / ".local" / "wp3"
    directory.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": 1,
        "checked_at_utc": now.isoformat(),
        "revision": revision(),
        "dirty_worktree": dirty_worktree(),
        "gta": gta_metadata(),
        "mode": "selected" if selected else "catalogue",
        "limits": {
            "max_attempts": 1,
            "deadline_seconds": DEADLINE_SECONDS,
            "text_max_output_tokens": TEXT_MAX_OUTPUT_TOKENS,
            "tool_max_output_tokens": TOOL_MAX_OUTPUT_TOKENS,
        },
        "checks": records,
    }
    path = directory / f"provider-check-{now.strftime('%Y%m%dT%H%M%S%fZ')}.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return path


async def run(
    env_file: Path, models: list[tuple[ProviderType, str]], *, tools: bool
) -> int:
    if not env_file.is_absolute() or not env_file.is_file():
        raise ValueError("--env-file must name an existing absolute file.")
    parsed = dotenv_values(env_file, interpolate=False)
    source = {key: value for key, value in parsed.items() if isinstance(value, str)}
    credentials = installation_credentials(source)
    if models:
        records = []
        for provider, model in models:
            if provider not in credentials:
                records.append(
                    {
                        "provider": provider,
                        "model": model,
                        "mode": "tools" if tools else "text",
                        "status": "failed",
                        "error": "not_configured",
                    }
                )
                continue
            try:
                records.append(
                    await check_model(
                        provider, model, credentials[provider], tools=tools
                    )
                )
            except Exception as error:
                records.append(
                    {
                        "provider": provider,
                        "model": model,
                        "mode": "tools" if tools else "text",
                        "status": "failed",
                        "error": error_code(error),
                    }
                )
    else:
        records = await list_models(credentials)
    path = write_report(records, selected=bool(models))
    for record in records:
        label = record["provider"] + (
            "=" + record["model"] if "model" in record else ""
        )
        if "models" in record:
            print(f"{label}: {', '.join(record['models']) or '(none)'}")
        else:
            print(
                f"{label}: {record['status']}"
                + (f" ({record['error']})" if "error" in record else "")
            )
    print(f"Report: {path}")
    return (
        0
        if records and all(item["status"] in {"passed", "listed"} for item in records)
        else 1
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", required=True, type=Path)
    parser.add_argument("--model", action="append", type=parse_model, default=[])
    parser.add_argument(
        "--tools",
        action="store_true",
        help="Check one toy tool roundtrip per selected model.",
    )
    options = parser.parse_args()
    if options.tools and not options.model:
        parser.error("--tools requires at least one --model.")
    try:
        return asyncio.run(run(options.env_file, options.model, tools=options.tools))
    except ValueError as error:
        parser.error(str(error))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
