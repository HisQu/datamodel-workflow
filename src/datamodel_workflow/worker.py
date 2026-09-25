"""Standalone annotation and modelling worker; one process per deployment."""

from __future__ import annotations

import argparse
import asyncio
import signal
from functools import partial
from pathlib import Path


async def run_worker(*, lock_file: Path, until_idle: bool) -> None:
    from .env import load_application_runtime

    settings = load_application_runtime()
    from .runtime_bootstrap import install_global_log_redaction

    install_global_log_redaction()

    from MongoDBAPI import database_connector  # type: ignore[import-untyped]

    from .runtime.generation import WorkflowExecutor, thread_service
    from .connections.service import COLLECTION as CONNECTIONS_COLLECTION, ConnectionService
    from .generation.credentials import configured_provider_base_urls
    from .runtime.snapshots import close_snapshot_source
    from .threads.worker import ThreadWorker, singleton_lock
    from .threads.batches import BatchService

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(signum, stop.set)
        except NotImplementedError:  # Windows: asyncio.run handles Ctrl+C cancellation.
            pass
    with singleton_lock(lock_file):
        try:
            service = await thread_service(settings)
            batches = BatchService(service)
            await batches.ensure_indexes()
            worker = ThreadWorker(
                service.queue,
                WorkflowExecutor(
                    settings.workflow.worker.concurrency,
                    connections=ConnectionService(
                        service.repository.threads.database[CONNECTIONS_COLLECTION],
                        provider_base_urls=configured_provider_base_urls(),
                    ),
                ),
                policy=settings.workflow.worker,
                acceptance=service.acceptance,
                reconcile_batches=partial(
                    batches.reconcile_pending, project_id=settings.project.project_id,
                ),
            )
            await worker.recover()
            await worker.run(stop=stop, until_idle=until_idle)
        finally:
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
    try:
        asyncio.run(run_worker(lock_file=args.lock_file, until_idle=args.until_idle))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
