"""The staged-page operations consumed by installed-source capture."""

from __future__ import annotations

from typing import Any, Literal, Protocol
from collections.abc import Awaitable, Callable

from .commands import ImportCapture, ImportPageIdentity, ImportPayload
from .config import MongoConnection
from datamodel_workflow.core.errors import InvalidRequest
from ..models import CorpusScope


class ScanBlocked(InvalidRequest):
    def __init__(
        self,
        kind: Literal[
            "access_denied",
            "disabled",
            "configuration_changed",
            "source_changed",
            "policy_unavailable",
        ],
    ) -> None:
        self.kind = kind
        super().__init__(
            "Source scan is blocked; restore access or refresh its source configuration.",
            code=f"corpus.scan.{kind}",
        )


ScanSelectionReader = Callable[[CorpusScope, str, str], Awaitable[MongoConnection]]


class ImportCaptureStore(Protocol):
    async def resume(
        self, scope: CorpusScope, owner_id: str, operation_id: str, request_sha256: str
    ) -> dict[str, Any] | None: ...

    async def stage(
        self,
        *,
        scope: CorpusScope,
        owner_id: str,
        page: ImportPageIdentity,
        capture: ImportCapture,
        payload: ImportPayload,
    ) -> dict[str, Any]: ...
