"""Installed Mongo source reads and scan work for the shared deployment worker."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from datetime import UTC, datetime
from typing import Any

from pymongo import AsyncMongoClient
from pydantic import ValidationError
from pydantic_settings import SettingsError

from datamodel_workflow.runtime.settings.deployment import load_corpus_source_uri
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.project_settings import (
    load_current_project,
    require_project_permission,
)
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.projects.administration import ProjectAccessDenied
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from ..corpus.imports.config import MongoConnection, MongoSourceConfig, ScanPolicy
from ..corpus.imports.ports import ScanBlocked
from ..corpus.imports.readers import (
    MongoReadError,
    MongoReadResult,
)
from .corpus.mongo_source import read_mongo_page
from .corpus.imports.scan import ScanService
from .io_failures import STORAGE_FAILURES
from ..corpus.models import CorpusScope, SourceConflict
from ..corpus.service import CorpusService
from ..runtime.corpus.repository import CorpusRepository
from ..threads.work_scheduler import WorkSource

logger = logging.getLogger(__name__)


async def current_scan_connection(
    settings: ApplicationSettings,
    database: Any,
    scope: CorpusScope,
    owner_id: str,
    connection_id: str,
) -> MongoConnection:
    """Reload saved policy under fresh installation ceilings for each sensitive page use."""
    try:
        project = await load_current_project(settings, database)
        await require_project_permission(
            settings, database, owner_id, Permission.CORPUS_EDIT
        )
    except (ProjectAccessDenied, ResourceNotFound):
        raise ScanBlocked("access_denied") from None
    except (SettingsError, ValidationError, InvalidRequest):
        raise ScanBlocked("policy_unavailable") from None
    except STORAGE_FAILURES:
        raise ScanBlocked("policy_unavailable") from None
    if scope != CorpusScope(project.project_id, project.corpus_id):
        raise ScanBlocked("configuration_changed")
    if not project.corpus_imports.enabled:
        raise ScanBlocked("disabled")
    connection = next(
        (
            item
            for item in project.corpus_imports.connections
            if item.source_id == connection_id
        ),
        None,
    )
    if connection is None:
        raise ScanBlocked("configuration_changed")
    return connection


async def read_installed_mongo(
    connection: MongoConnection, after_id: str | None
) -> MongoReadResult:
    uri = load_corpus_source_uri(connection)
    if uri is None:
        raise MongoReadError("unavailable", "Source connection is not configured")
    # The request supplies only a connection ID. Host, database, collection,
    # projection and time/size limits are controlled by the installation.
    client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(
        uri.get_secret_value(),
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        socketTimeoutMS=connection.max_time_ms + 1000,
        maxPoolSize=2,
        retryReads=False,
        appname="dmw-corpus-preview",
    )
    async with client:
        selection = MongoSourceConfig.model_validate(
            connection.model_dump(exclude={"label", "uri_env"})
        )
        return await read_mongo_page(client, selection, after_id=after_id)


class ScanWorker:
    def __init__(
        self,
        scans: ScanService,
        corpus: CorpusService[CorpusRepository],
        policy: ScanPolicy,
    ) -> None:
        self.scans = scans
        self.corpus = corpus
        self.policy = policy

    async def claim_work(self) -> Coroutine[Any, Any, None] | None:
        claim = await self.scans.claim_next(
            scope=self.corpus.scope,
            now=datetime.now(UTC),
            lease_seconds=self.policy.lease_seconds,
        )
        return self._execute(claim) if claim is not None else None

    async def _execute(self, claim: dict[str, Any]) -> None:
        try:
            await asyncio.wait_for(
                self.scans.step(self.corpus, claim),
                self.policy.page_timeout_seconds,
            )
        except TimeoutError:
            # A late page cannot advance the cursor; the claim lease permits replay.
            logger.warning("Installed source scan page timed out")
        except SourceConflict:
            # Stop or another owner action invalidated this claim while the page was read.
            logger.info("Installed source scan claim changed")
        except Exception as error:
            logger.error("Installed source scan page failed: %s", type(error).__name__)
            raise RuntimeError("installed source scan worker stopped") from None

    def source(self) -> WorkSource:
        return WorkSource("imports", self.claim_work, self.policy.max_concurrent_pages)
