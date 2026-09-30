"""One bounded GTA local completion for a gateway dispatch."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from .providers import codex_profile, gemini_profile, validate_gemini_profile_paths

_FAILURES = frozenset(
    {
        "authentication_required",
        "capability_blocked",
        "provider_failed",
        "outcome_unknown",
    }
)


@dataclass(frozen=True)
class Dispatch:
    request_id: str
    expires_at: datetime
    request: dict[str, Any]


def parse_dispatch(frame: dict[str, Any]) -> Dispatch:
    if set(frame) != {"version", "type", "request_id", "expires_at", "request"}:
        raise ValueError("Invalid completion frame")
    if frame["version"] != 1 or frame["type"] != "complete":
        raise ValueError("Unsupported completion frame")
    request_id = frame["request_id"]
    if not isinstance(request_id, str) or len(request_id) != 32:
        raise TypeError("Invalid dispatch identifier")
    try:
        UUID(request_id)
        expiry = datetime.fromisoformat(frame["expires_at"])
    except (ValueError, TypeError) as error:
        raise ValueError("Invalid dispatch identity or expiry") from error
    if expiry.tzinfo is None or not isinstance(frame["request"], dict):
        raise ValueError("Invalid dispatch expiry or request")
    return Dispatch(request_id, expiry.astimezone(UTC), frame["request"])


def failure(request_id: str, error_code: str) -> dict[str, Any]:
    if error_code not in _FAILURES:
        raise ValueError("Invalid remote failure code")
    return {
        "version": 1,
        "type": "failure",
        "request_id": request_id,
        "error_code": error_code,
    }


async def run_dispatch(
    dispatch: Dispatch,
    *,
    codex_home: Path | None = None,
    codex_native_executable: Path | None = None,
    gemini_home: Path | None = None,
    gemini_cli_bundle: Path | None = None,
    gemini_node_executable: Path | None = None,
) -> dict[str, Any]:
    """Validate local-only scope, prove capability, and delegate one call to GTA."""
    remaining = (dispatch.expires_at - datetime.now(UTC)).total_seconds()
    if remaining <= 0:
        return failure(dispatch.request_id, "capability_blocked")
    try:
        validate_gemini_profile_paths(gemini_home, gemini_cli_bundle, gemini_node_executable)
    except ValueError:
        return failure(dispatch.request_id, "capability_blocked")
    try:
        from gta.completion.errors import (
            AuthenticationError,
            GTAProviderError,
            InvalidRequestError,
            ProviderCleanupError,
            UnavailableError,
        )
        from gta.completion.local import (
            local_completion_adapter,
        )
        from gta.completion.models import (
            request_from_dict,
        )
    except ImportError:
        return failure(dispatch.request_id, "capability_blocked")

    try:
        request = request_from_dict(dispatch.request)
    except (TypeError, ValueError):
        return failure(dispatch.request_id, "capability_blocked")
    if (
        request.connection_mode != "local"
        or datetime.now(UTC) >= dispatch.expires_at
    ):
        return failure(dispatch.request_id, "capability_blocked")
    try:
        adapter = local_completion_adapter(
            request.provider,
            codex_profile=codex_profile(codex_home, codex_native_executable),
            gemini_profile=gemini_profile(gemini_home, gemini_cli_bundle, gemini_node_executable),
        )
        try:
            response = await asyncio.wait_for(
                adapter.complete(request, credentials=None),
                timeout=max(
                    0.001, (dispatch.expires_at - datetime.now(UTC)).total_seconds()
                ),
            )
        finally:
            await adapter.close()
        return {
            "version": 1,
            "type": "result",
            "request_id": dispatch.request_id,
            "response": response.to_dict(),
        }
    except AuthenticationError:
        return failure(dispatch.request_id, "authentication_required")
    except (InvalidRequestError, UnavailableError):
        return failure(dispatch.request_id, "capability_blocked")
    except ProviderCleanupError:
        return failure(dispatch.request_id, "outcome_unknown")
    except TimeoutError:
        return failure(dispatch.request_id, "outcome_unknown")
    except GTAProviderError:
        return failure(dispatch.request_id, "provider_failed")
    except Exception:  # noqa: BLE001 - no exception text or secret crosses the wire
        return failure(dispatch.request_id, "outcome_unknown")
