# ruff: noqa: E402
import atexit
import asyncio
import logging
import multiprocessing
import os
import threading
from collections.abc import Coroutine
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from typing import Any, Optional, TypeVar

from .env_utils import parse_positive_int
from .runtime_bootstrap import ensure_stdlib_uuid_preload, install_global_log_redaction

install_global_log_redaction()
ensure_stdlib_uuid_preload()

from .upstream_compat import install_all_upstream_compat_patches

logger = logging.getLogger(__name__)

_BACKGROUND_EXECUTOR: Optional[ProcessPoolExecutor] = None
_NER_EXECUTOR: Optional[ProcessPoolExecutor] = None
_WORKER_ASYNCIO_RUNNER: asyncio.Runner | None = None
_WORKER_ASYNCIO_RUNNER_PID: int | None = None
_WorkerResult = TypeVar("_WorkerResult")

DEFAULT_BACKGROUND_WORKER_PROCESSES = max(2, min(8, os.cpu_count() or 2))
DEFAULT_NER_WORKER_PROCESSES = 1


def _run_on_worker_event_loop(
    coroutine: Coroutine[Any, Any, _WorkerResult],
) -> _WorkerResult:
    """Run one worker job on the process's persistent event loop.

    Haiu and LightRAG keep process-global asynchronous storage locks. Reusing
    one loop per process keeps those locks attached to their owning loop when
    a process-pool worker handles sequential ontology requests.

    :param coroutine: Worker coroutine to execute.
    :return: Coroutine result.
    """
    return _get_worker_asyncio_runner().run(coroutine)


def _get_worker_asyncio_runner() -> asyncio.Runner:
    """Return the persistent asynchronous runner for the current process.

    :return: Process-local runner that owns one event loop.
    """
    global _WORKER_ASYNCIO_RUNNER, _WORKER_ASYNCIO_RUNNER_PID
    pid = os.getpid()
    if _WORKER_ASYNCIO_RUNNER is None or _WORKER_ASYNCIO_RUNNER_PID != pid:
        if _WORKER_ASYNCIO_RUNNER is not None:
            _WORKER_ASYNCIO_RUNNER.close()
        _WORKER_ASYNCIO_RUNNER = asyncio.Runner()
        _WORKER_ASYNCIO_RUNNER_PID = pid
    return _WORKER_ASYNCIO_RUNNER


def _close_worker_asyncio_runner() -> None:
    """Close asynchronous resources before the worker process exits.

    :return: None.
    """
    global _WORKER_ASYNCIO_RUNNER, _WORKER_ASYNCIO_RUNNER_PID
    if _WORKER_ASYNCIO_RUNNER is not None:
        _WORKER_ASYNCIO_RUNNER.close()
    _WORKER_ASYNCIO_RUNNER = None
    _WORKER_ASYNCIO_RUNNER_PID = None


atexit.register(_close_worker_asyncio_runner)


def _get_background_worker_processes() -> int:
    return parse_positive_int(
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


def _get_ner_executor() -> ProcessPoolExecutor:
    """Return the isolated process executor used for NER generation.

    NER loads native FAISS state and owns asynchronous MongoDB/provider clients.
    A fresh process for each annotation prevents state left by one completed or
    aborted annotation from poisoning the next request.

    :return: Executor dedicated to one NER annotation at a time.
    """
    global _NER_EXECUTOR
    if _NER_EXECUTOR is None:
        mp_context = multiprocessing.get_context("spawn")
        _NER_EXECUTOR = ProcessPoolExecutor(
            max_workers=DEFAULT_NER_WORKER_PROCESSES,
            mp_context=mp_context,
            max_tasks_per_child=1,
        )
        logger.info(
            "Initialized isolated NER worker executor with %s process.",
            DEFAULT_NER_WORKER_PROCESSES,
        )
    return _NER_EXECUTOR


def _replace_broken_ner_executor() -> None:
    """Discard a crashed NER executor so the next request gets a clean worker.

    :return: None.
    """
    global _NER_EXECUTOR
    if _NER_EXECUTOR is not None:
        _NER_EXECUTOR.shutdown(wait=False, cancel_futures=True)
    _NER_EXECUTOR = None


def shutdown_background_workers() -> None:
    global _BACKGROUND_EXECUTOR, _NER_EXECUTOR
    if _BACKGROUND_EXECUTOR is not None:
        _BACKGROUND_EXECUTOR.shutdown(wait=False, cancel_futures=True)
        _BACKGROUND_EXECUTOR = None
    if _NER_EXECUTOR is not None:
        _NER_EXECUTOR.shutdown(wait=False, cancel_futures=True)
        _NER_EXECUTOR = None
    logger.info("Background worker pools shut down.")


def _schedule_progress_update_from_worker(
    *,
    session_id: str,
    owner_user_id: str,
    step: str,
    percent: float,
    pending_tasks: set[asyncio.Task[Any]],
) -> None:
    from .progress_sessions import update_progress

    def _write_progress_update_sync() -> None:
        error: list[BaseException] = []

        def _runner() -> None:
            try:
                asyncio.run(
                    update_progress(
                        session_id=session_id,
                        owner_user_id=owner_user_id,
                        step=step,
                        percent=percent,
                    )
                )
            except BaseException as exc:
                error.append(exc)

        thread = threading.Thread(target=_runner, daemon=True)
        thread.start()
        thread.join(timeout=10)
        if thread.is_alive():
            logger.warning(
                "Worker progress update timed out for session '%s'.",
                session_id,
            )
            return
        if error:
            raise error[0]

    loop = asyncio.get_running_loop()
    if loop.is_running():
        try:
            _write_progress_update_sync()
            return
        except Exception:
            logger.exception(
                "Worker progress update failed for session '%s'.",
                session_id,
            )
            return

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
    return _run_on_worker_event_loop(_run_ner_generation_async(payload))


async def _run_ner_generation_async(payload: dict[str, Any]) -> dict[str, Any]:
    ensure_stdlib_uuid_preload()
    from ner.scripts.ner_pipeline import run_ner_pipeline
    from .i18n import t as _t

    session_id = payload["session_id"]
    owner_user_id = payload["owner_user_id"]
    locale = str(payload.get("locale") or "de")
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

    if result is None:
        message = _t("ner.generation_failed", locale=locale)
        return {
            "success": False,
            "message": message,
            "processed_data": {},
            "errors": [message],
        }

    success = bool(result.success)
    has_processed_data = bool(result.processed_data)
    if success and has_processed_data:
        message = _t("ner.generation_completed", locale=locale)
        errors: list[str] = []
    elif success:
        message = _t("ner.generation_completed_without_output", locale=locale)
        errors = [message]
    else:
        pipeline_message = str(result.message or "").strip()
        message = pipeline_message or _t("ner.generation_failed", locale=locale)
        errors = result.errors or [message]

    return {
        "success": success,
        "message": message,
        "processed_data": result.processed_data,
        "errors": errors,
    }


def _run_ontology_generation_sync(payload: dict[str, Any]) -> dict[str, Any]:
    return _run_on_worker_event_loop(_run_ontology_generation_async(payload))


async def _run_ontology_generation_async(payload: dict[str, Any]) -> dict[str, Any]:
    ensure_stdlib_uuid_preload()
    install_all_upstream_compat_patches()
    from .generation_retry import run_generate_ontology_with_unavailable_retries
    from .i18n import t as _t

    session_id = payload["session_id"]
    owner_user_id = payload["owner_user_id"]
    locale = str(payload.get("locale") or "de")
    pending_progress_tasks: set[asyncio.Task[Any]] = set()

    def _progress_callback(step: str, percent: float) -> None:
        _schedule_progress_update_from_worker(
            session_id=session_id,
            owner_user_id=owner_user_id,
            step=step,
            percent=percent,
            pending_tasks=pending_progress_tasks,
        )

    generation_outcome = await run_generate_ontology_with_unavailable_retries(
        request_data=payload["request_data"],
        model_name=payload["model_name"],
        locale=locale,
        progress_callback=_progress_callback,
        retry_progress_message_factory=lambda next_attempt, total_attempts: _t(
            "ontology.model_temporarily_unavailable_retrying",
            locale=locale,
            next_attempt=next_attempt,
            total_attempts=total_attempts,
        ),
        final_failure_message=_t(
            "ontology.generation_failed_after_retries", locale=locale
        ),
    )

    if pending_progress_tasks:
        await asyncio.gather(*list(pending_progress_tasks), return_exceptions=True)

    return {
        "generation_outcome": generation_outcome.model_dump(),
    }


async def submit_ner_generation(payload: dict[str, Any]) -> dict[str, Any]:
    """Run one NER job in an isolated worker and recover from worker death.

    :param payload: Serializable NER pipeline input.
    :return: NER pipeline result payload.
    """
    executor = _get_ner_executor()
    try:
        return await _run_worker_job(executor, _run_ner_generation_sync, payload)
    except BrokenProcessPool:
        logger.exception(
            "NER worker process terminated; recreating the isolated NER executor "
            "and retrying this annotation once."
        )
        _replace_broken_ner_executor()
        return await _run_worker_job(
            _get_ner_executor(), _run_ner_generation_sync, payload
        )


async def _run_worker_job(
    executor: ProcessPoolExecutor,
    worker: Any,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Await one serializable background-worker call.

    :param executor: Process pool that owns the worker process.
    :param worker: Pickleable synchronous worker function.
    :param payload: Serializable worker input.
    :return: Worker result payload.
    """
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(executor, worker, payload)


async def submit_ontology_generation(payload: dict[str, Any]) -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        _get_executor(),
        _run_ontology_generation_sync,
        payload,
    )
