import asyncio
import importlib.util
import logging
import multiprocessing
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from typing import Any, Optional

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


def _ensure_stdlib_uuid() -> None:
    """
    Some third-party deps mutate sys.path at runtime and can shadow stdlib `uuid`
    with the legacy PyPI `uuid` package (Python 2 syntax). Pin stdlib uuid here.
    """
    loaded_uuid = sys.modules.get("uuid")
    loaded_uuid_path = str(getattr(loaded_uuid, "__file__", "")).lower()
    if loaded_uuid and "site-packages/uuid.py" not in loaded_uuid_path.replace("\\", "/"):
        return

    if loaded_uuid is not None:
        sys.modules.pop("uuid", None)

    stdlib_uuid_path = os.path.join(os.path.dirname(os.__file__), "uuid.py")
    spec = importlib.util.spec_from_file_location("uuid", stdlib_uuid_path)
    if spec is None or spec.loader is None:
        import uuid as stdlib_uuid  # noqa: PLC0415

        sys.modules["uuid"] = stdlib_uuid
        return

    uuid_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(uuid_module)
    sys.modules["uuid"] = uuid_module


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
    _ensure_stdlib_uuid()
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
    _ensure_stdlib_uuid()
    # Import inside worker so we reuse the exact same resilience wrappers as API runtime.
    from . import app as app_module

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

    generated_data, pipeline_error = await app_module._run_generate_ontology_with_unavailable_retries(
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


_ensure_stdlib_uuid()
