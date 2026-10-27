"""The first `ResearchSpaceRuntime` (K-13): what `just rs-restart` does today.

It sends the composed configuration graphs (`install/graphs.json`) to ResearchSpace's store
through its configured export target, restarts only the `researchspace` service of the
Compose stack, and waits until ResearchSpace answers. It
never starts, stops or removes the stack: that is F9's supervisor's job, which will
implement the same port. It needs the `docker` CLI and access to the stack's Docker engine
from the server process (K-13, host needs).
"""

from __future__ import annotations

import asyncio
import json
import time
import urllib.error
import urllib.request
from typing import TYPE_CHECKING, Final, final

from dmw.data.knowledge.researchspace.commands import run_command
from dmw.data.knowledge.researchspace.ports import RuntimeStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Iri

if TYPE_CHECKING:
    from dmw.data.knowledge.exporters.graph_store_client import GraphStoreClient
    from dmw.data.knowledge.researchspace.ports import Configuration
    from dmw.kernel.config import ResearchSpaceSettings

_POLL_SECONDS: Final = 1.0
_STATUS_SECONDS: Final = 20


@final
class ComposeResearchSpaceRuntime:
    __slots__ = ("_settings", "_store")

    def __init__(self, settings: ResearchSpaceSettings, store: GraphStoreClient | None) -> None:
        """`store`: the export target ResearchSpace reads; `None` without a ResearchSpace."""
        self._settings = settings
        self._store = store

    def _compose(self, *arguments: str) -> list[str]:
        runtime = self._settings.runtime
        return ["docker", "compose", "-f", str(runtime.compose_file.resolve()), *arguments]

    async def apply_configuration(self, configuration: Configuration) -> None:
        settings = self._settings
        await self._install(configuration)
        restart = await run_command(
            self._compose("restart", settings.runtime.service),
            step="restart",
            timeout_seconds=settings.timeout_seconds,
        )
        if restart.exit_code != 0:
            msg = "restart"
            raise _unavailable(msg, restart.last_lines)
        if settings.runtime.ready_url and not await asyncio.to_thread(self._wait_until_ready):
            raise DmwError(
                ErrorCode.RESEARCHSPACE_UNAVAILABLE,
                "ResearchSpace did not answer after its restart; it may still be starting.",
                details={
                    "step": "ready",
                    "setting": "data.researchspace.runtime.ready_timeout_seconds",
                },
            )

    async def _install(self, configuration: Configuration) -> None:
        if self._store is None:
            raise DmwError(
                ErrorCode.RESEARCHSPACE_NOT_CONFIGURED,
                "ResearchSpace is not configured on this installation.",
                details={"setting": "data.researchspace.export_target"},
            )
        try:
            for graph in configuration.remove:
                await self._store.delete_async(Iri(graph))
            for entry in configuration.install:
                body = await asyncio.to_thread(entry.n_triples.read_bytes)
                await self._store.replace_async(Iri(entry.graph), body)
        except DmwError as error:
            msg = "install"
            raise _unavailable(msg, error.message) from error

    async def status(self) -> RuntimeStatus:
        try:
            result = await run_command(
                self._compose("ps", "--all", "--format", "json", self._settings.runtime.service),
                step="status",
                timeout_seconds=_STATUS_SECONDS,
            )
        except DmwError:
            return RuntimeStatus.UNREACHABLE
        if result.exit_code != 0:
            return RuntimeStatus.UNREACHABLE
        return service_status(result.stdout)

    def _wait_until_ready(self) -> bool:
        runtime = self._settings.runtime
        deadline = time.monotonic() + runtime.ready_timeout_seconds
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(runtime.ready_url, timeout=_POLL_SECONDS * 5):  # noqa: S310 - configured http(s) URL
                    return True
            except urllib.error.HTTPError as error:
                if error.code < 500:
                    return True
            except (urllib.error.URLError, OSError):
                pass
            time.sleep(_POLL_SECONDS)
        return False


def service_status(output: str) -> RuntimeStatus:
    """Read `docker compose ps --format json`: one JSON array (older Compose) or one object
    per line (newer)."""
    text = output.strip()
    if not text:
        return RuntimeStatus.STOPPED
    try:
        parsed = json.loads(text)
        entries = parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError:
        try:
            entries = [json.loads(line) for line in text.splitlines() if line.strip()]
        except json.JSONDecodeError:
            return RuntimeStatus.UNREACHABLE
    running = any(
        isinstance(entry, dict) and str(entry.get("State", "")).lower() == "running"
        for entry in entries
    )
    return RuntimeStatus.RUNNING if running else RuntimeStatus.STOPPED


def _unavailable(step: str, said: str) -> DmwError:
    return DmwError(
        ErrorCode.RESEARCHSPACE_UNAVAILABLE,
        f"ResearchSpace could not take the configuration (step '{step}').",
        details={"step": step, "tool": said},
    )
