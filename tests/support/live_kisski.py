"""Real KISSKI calls for opt-in live tests: one guarded adapter, saved recordings.

KISSKI is GWDG's academic model service and costs nothing per call, but it has
rate limits managed by GTA. A test budget guard caps calls across the session.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pytest
from gta.completion import CompletionService, Credentials
from gta.completion.providers import create_api_completion_service
from gta.completion.errors import UnavailableError
from gta.completion.service import CompletionAdapter
from gta.provider_errors import ProviderRequestTimeoutError

from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.pipeline.models import Checkpoint, PreparedRun, RecordedRun

KEY_NAME = "KISSKI_API_KEY"
# Newest fast model under 100B on KISSKI that answers without hidden reasoning.
DEFAULT_MODEL = "gemma-4-31b-it"

# Provider limits are not pipeline failures; the tests report them as xfail.
PROVIDER_LIMITS = (ProviderRequestTimeoutError, UnavailableError)

# Room for one correction round per stage; well below KISSKI's rate limits.
LIVE_LIMITS = RunLimits(
    feedback_limit=2,
    max_provider_calls_per_stage=4,
    max_total_provider_calls=12,
    request_token_budget=32_000,
)


def read_key(path: Path) -> str:
    """The key from an ignored env file; the value is never printed."""
    if not path.is_file():
        pytest.skip(f"no KISSKI key file at {path}")
    for line in path.read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == KEY_NAME and value.strip():
            return value.strip().strip('"').strip("'")
    pytest.skip(f"{path} has no {KEY_NAME}")


@dataclass
class CallGuard:
    """Session-wide call budget, independent of GTA transport policy."""

    max_calls: int
    calls: int = 0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def admit(self) -> None:
        async with self._lock:
            if self.calls >= self.max_calls:
                pytest.fail(
                    f"live call cap of {self.max_calls} reached; raise --live-max-calls",
                    pytrace=False,
                )
            self.calls += 1


class GuardedAdapter:
    def __init__(self, adapter: CompletionAdapter, guard: CallGuard):
        self.adapter, self.guard = adapter, guard

    async def complete(self, request, credentials):
        await self.guard.admit()
        return await self.adapter.complete(request, credentials)

    async def close(self):
        await self.adapter.close()


@dataclass(frozen=True)
class LiveKisski:
    # Kept out of repr so failure reports never show the key.
    key: str = field(repr=False)
    model: str
    guard: CallGuard
    record_dir: Path

    def selection(self) -> CompletionSelection:
        return CompletionSelection(provider="kisski", model=self.model)

    def service(self) -> CompletionService:
        service = create_api_completion_service("kisski")
        service.adapter = GuardedAdapter(service.adapter, self.guard)
        return service

    def credentials(self) -> Credentials:
        return Credentials(api_key=self.key)

    def record(
        self, name: str, prepared: PreparedRun, checkpoints: tuple[Checkpoint, ...]
    ) -> Path:
        """Save the run for `scripts/compare_recorded_runs.py`."""
        self.record_dir.mkdir(parents=True, exist_ok=True)
        path = self.record_dir / f"{name}.json"
        path.write_text(
            RecordedRun(prepared=prepared, checkpoints=checkpoints).model_dump_json(
                indent=2
            ),
            encoding="utf-8",
        )
        return path


def record_dir(root: Path, model: str) -> Path:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return root / model / stamp
