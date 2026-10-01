"""The staged-page operations consumed by installed-source capture."""

from __future__ import annotations

from typing import Any, Protocol

from .commands import ImportCapture, ImportPageIdentity, ImportPayload
from ..models import CorpusScope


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
