"""Run durable generation and source-import work under one deployment lifecycle."""

from __future__ import annotations

import argparse
import asyncio
import signal
from pathlib import Path
from functools import partial

from datamodel_workflow.runtime.settings.deployment import load_database_settings
import contextlib


def _shutdown_event() -> asyncio.Event:
    """Wire graceful scheduler shutdown to the platform's available signals."""
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        # Windows: asyncio.run handles Ctrl+C cancellation.
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(signum, stop.set)
    return stop


async def run_worker(*, lock_file: Path, until_idle: bool) -> None:
    from datamodel_workflow.runtime.settings.application import (
        capture_application_environment,
    )
    from datamodel_workflow.runtime.settings.bootstrap import load_application_runtime

    application_environment = capture_application_environment()
    settings = load_application_runtime(environ=application_environment)
    from MongoDBAPI import database_connector
    from .runtime.mongo_topology import require_transactions

    from .runtime.pipeline import PipelineExecutor, build_pipeline_runtime
    from datamodel_workflow.runtime.connections import (
        COLLECTION as CONNECTIONS_COLLECTION,
        ConnectionService,
    )
    from datamodel_workflow.runtime.connection_usage import ConnectionUsageService
    from .runtime.runners import build_runner_service
    from .runtime.credentials import (
        configured_provider_base_urls,
        installation_credentials,
    )

    installed_provider_credentials = installation_credentials()
    from .runtime.demo import demo_completion_factory
    from .runtime.snapshots import close_snapshot_source
    from .runtime.worker_lock import singleton_lock
    from .threads.pipeline import PipelineWorker
    from .threads.work_scheduler import WorkScheduler, WorkSource
    from .runtime.corpus.imports.service import ImportService
    from .runtime.corpus.imports.scan import ScanService
    from .runtime.corpus_imports import (
        ScanWorker,
        read_installed_mongo,
        current_scan_connection,
    )
    from .runtime.corpus.sources import installed_corpus_source
    from .runtime.inputs import CurrentCorpusAccess

    from .runtime.bounded_execution import configure_sandbox, close_sandbox

    stop = _shutdown_event()
    with singleton_lock(lock_file):
        try:
            configure_sandbox(settings.sandbox)
            database = await database_connector.get_db(load_database_settings().name)
            await require_transactions(database)
            service = await build_pipeline_runtime(settings, database=database)
            corpus = installed_corpus_source(
                settings.project,
                service.store.database,
            )
            await corpus.repository.ensure_indexes()
            usage = ConnectionUsageService(
                service.store.database,
                resource_policy=settings.project.usage_limits,
            )
            await usage.ensure_indexes()
            runner_service = build_runner_service(
                service.store.database,
                policy=settings.runners,
            )
            await runner_service.ensure_indexes()
            worker = PipelineWorker(
                service.store,
                PipelineExecutor(
                    service.registry,
                    concurrency=settings.workflow.worker.concurrency,
                    access=CurrentCorpusAccess(settings, database),
                    connections=ConnectionService(
                        database[CONNECTIONS_COLLECTION],
                        provider_base_urls=configured_provider_base_urls(),
                    ),
                    usage=usage,
                    dispatch=runner_service.dispatch,
                    project=settings.project,
                    installation=installed_provider_credentials,
                    completion_factory=demo_completion_factory(),
                ),
            )
            await service.store.recover_interrupted()
            sources = [
                WorkSource(
                    "threads", worker.claim_work, settings.workflow.worker.concurrency
                )
            ]
            imports_config = settings.project.corpus_imports
            if imports_config.enabled and imports_config.connections:
                scans = ScanService(
                    ImportService(corpus.repository, imports_config.limits),
                    connections=imports_config.connections,
                    reader=read_installed_mongo,
                    selection_reader=partial(
                        current_scan_connection, settings, database
                    ),
                )
                await scans.ensure_indexes()
                sources.append(ScanWorker(scans, corpus, imports_config.scans).source())
            await WorkScheduler(
                tuple(sources),
                concurrency=settings.workflow.worker.concurrency,
                poll_seconds=settings.workflow.worker.poll_seconds,
            ).run(stop=stop, until_idle=until_idle)
        finally:
            close_sandbox()
            await database_connector.close_mongo_client()
            close_snapshot_source()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--lock-file",
        type=Path,
        default=Path(".local/workflow-worker.lock"),
        help="All workers for this deployment must share this lock file.",
    )
    parser.add_argument(
        "--until-idle", action="store_true", help="Process currently due jobs and exit."
    )
    args = parser.parse_args(argv)
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run_worker(lock_file=args.lock_file, until_idle=args.until_idle))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
