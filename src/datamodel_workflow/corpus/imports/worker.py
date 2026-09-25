"""One bounded installed-source page per shared-worker claim."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from datetime import UTC, datetime
from typing import Any

from ...runtime.work_scheduler import WorkSource
from ..models import SourceConflict
from ..service import CorpusService
from .config import ScanPolicy
from .scan import ScanService

logger = logging.getLogger(__name__)


class ScanWorker:
    def __init__(self, scans: ScanService, corpus: CorpusService, policy: ScanPolicy) -> None:
        self.scans = scans
        self.corpus = corpus
        self.policy = policy

    async def claim_work(self) -> Coroutine[Any, Any, None] | None:
        claim = await self.scans.claim_next(
            scope=self.corpus.scope, now=datetime.now(UTC),
            lease_seconds=self.policy.lease_seconds,
        )
        return self._execute(claim) if claim is not None else None

    async def _execute(self, claim: dict[str, Any]) -> None:
        try:
            await asyncio.wait_for(
                self.scans.step(self.corpus, claim), self.policy.page_timeout_seconds,
            )
        except TimeoutError:
            # A late page cannot advance the cursor; the claim lease permits replay.
            logger.warning("Installed source scan page timed out")
        except SourceConflict:
            # Stop or another owner action invalidated this claim while the page was read.
            logger.info("Installed source scan claim changed")
        except Exception as error:  # noqa: BLE001 - keep source details out of worker logs
            logger.error("Installed source scan page failed: %s", type(error).__name__)
            raise RuntimeError("installed source scan worker stopped") from None

    def source(self) -> WorkSource:
        return WorkSource("imports", self.claim_work, self.policy.max_concurrent_pages)
