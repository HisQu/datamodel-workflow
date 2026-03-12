import asyncio
import logging
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from typing import Any, Optional

from .runtime_bootstrap import ensure_stdlib_uuid_preload

logger = logging.getLogger(__name__)

_BACKGROUND_EXECUTOR: Optional[ProcessPoolExecutor] = None

DEFAULT_BACKGROUND_WORKER_PROCESSES = max(2, min(8, os.cpu_count() or 2))


def _parse_positive_int(value: str | None, default: int) -> int:
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def _get_background_worker_processes() -> int:
    return _parse_positive_int(
        os.getenv("BACKGROUND_WORKER_PROCESSES"),
        DEFAULT_BACKGROUND_WORKER_PROCESSES,
    )


def _get_executor() -> ProcessPoolExecutor:
    global _BACKGROUND_EXECUTOR
    if _BACKGROUND_EXECUTOR is None:
        max_workers = _get_background_worker_processes()
        # Explicit spawn context keeps semantics consistent across platforms.
        mp_context = multiprocessing.get_context("spawn")
        _BACKGROUND_EXECUTOR = ProcessPoolExecutor(
            max_workers=max_workers,
            mp_context=mp_context,
        )
        logger.info(
            "Initialized background worker pool with %s process(es).",
            max_workers,
        )
    return _BACKGROUND_EXECUTOR


def shutdown_background_workers() -> None:
    global _BACKGROUND_EXECUTOR
    if _BACKGROUND_EXECUTOR is None:
        return

    _BACKGROUND_EXECUTOR.shutdown(wait=False, cancel_futures=True)
    _BACKGROUND_EXECUTOR = None
    logger.info("Background worker pool shut down.")


def _schedule_progress_update_from_worker(
    *,
    session_id: str,
    owner_user_id: str,
    step: str,
    percent: float,
    pending_tasks: set[asyncio.Task[Any]],
) -> None:
    from .progress_sessions import update_progress

    loop = asyncio.get_running_loop()
    task = loop.create_task(
        update_progress(
            session_id=session_id,
            owner_user_id=owner_user_id,
            step=step,
            percent=percent,
        )
    )
    pending_tasks.add(task)

    def _on_done(done_task: asyncio.Task[Any]) -> None:
        pending_tasks.discard(done_task)
        try:
            done_task.result()
        except Exception:
            logger.exception(
                "Worker progress update failed for session '%s'.",
                session_id,
            )

    task.add_done_callback(_on_done)


def _run_ner_generation_sync(payload: dict[str, Any]) -> dict[str, Any]:
    return asyncio.run(_run_ner_generation_async(payload))


async def _run_ner_generation_async(payload: dict[str, Any]) -> dict[str, Any]:
    ensure_stdlib_uuid_preload()
    from ner.scripts.ner_pipeline import run_ner_pipeline

    session_id = payload["session_id"]
    owner_user_id = payload["owner_user_id"]
    pending_progress_tasks: set[asyncio.Task[Any]] = set()

    def _progress_callback(step: str, percent: float) -> None:
        _schedule_progress_update_from_worker(
            session_id=session_id,
            owner_user_id=owner_user_id,
            step=step,
            percent=percent,
            pending_tasks=pending_progress_tasks,
        )

    result = await run_ner_pipeline(
        model=payload["model"],
        guideline_version=payload["guideline_version"],
        guideline_content=payload["guideline_content"],
        regest_ids=payload["regest_ids"],
        min_version=payload.get("min_version"),
        top_n=payload.get("top_n", 5),
        example_limit=payload.get("example_limit", 10),
        save_to_mongodb=False,
        progress_callback=_progress_callback,
    )

    if pending_progress_tasks:
        await asyncio.gather(*list(pending_progress_tasks), return_exceptions=True)

    return {
        "success": bool(result.success),
        "message": result.message,
        "processed_data": result.processed_data,
        "errors": result.errors,
    }


def _run_ontology_generation_sync(payload: dict[str, Any]) -> dict[str, Any]:
    return asyncio.run(_run_ontology_generation_async(payload))


async def _run_ontology_generation_async(payload: dict[str, Any]) -> dict[str, Any]:
    ensure_stdlib_uuid_preload()
    from .generation_retry import run_generate_ontology_with_unavailable_retries

    session_id = payload["session_id"]
    owner_user_id = payload["owner_user_id"]
    pending_progress_tasks: set[asyncio.Task[Any]] = set()

    def _progress_callback(step: str, percent: float) -> None:
        _schedule_progress_update_from_worker(
            session_id=session_id,
            owner_user_id=owner_user_id,
            step=step,
            percent=percent,
            pending_tasks=pending_progress_tasks,
        )

    generated_data, pipeline_error = await run_generate_ontology_with_unavailable_retries(
        request_data=payload["request_data"],
        model_name=payload["model_name"],
        progress_callback=_progress_callback,
    )

    if pending_progress_tasks:
        await asyncio.gather(*list(pending_progress_tasks), return_exceptions=True)

    return {
        "generated_data": generated_data,
        "pipeline_error": pipeline_error,
    }


async def submit_ner_generation(payload: dict[str, Any]) -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(_get_executor(), _run_ner_generation_sync, payload)


async def submit_ontology_generation(payload: dict[str, Any]) -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        _get_executor(),
        _run_ontology_generation_sync,
        payload,
    )


ensure_stdlib_uuid_preload()
