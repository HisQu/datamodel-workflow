"""Standalone annotation worker; start one process per database/deployment."""

from __future__ import annotations

import argparse
import asyncio
import signal
from pathlib import Path


async def run_worker(*, lock_file: Path, until_idle: bool) -> None:
    from .env import load_application_runtime

    settings = load_application_runtime()
    from .runtime_bootstrap import install_global_log_redaction

    install_global_log_redaction()

    from MongoDBAPI.database_connector import close_mongo_client  # type: ignore[import-untyped]
    from .generation_runtime import AnnotationExecutor, thread_service
    from .snapshot_runtime import close_snapshot_source
    from .threads.worker import ThreadWorker, singleton_lock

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
            worker = ThreadWorker(
                service.queue,
                AnnotationExecutor(settings.workflow.worker.concurrency),
                policy=settings.workflow.worker,
                acceptance=service.acceptance,
            )
            await worker.recover()
            await worker.run(stop=stop, until_idle=until_idle)
        finally:
            await close_mongo_client()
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
