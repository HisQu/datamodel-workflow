# ruff: noqa: E402
import asyncio
import logging
import multiprocessing
import os
import threading
from concurrent.futures import ProcessPoolExecutor
from typing import Any, Optional

from .env_utils import parse_positive_int
from .runtime_bootstrap import ensure_stdlib_uuid_preload, install_global_log_redaction

install_global_log_redaction()
ensure_stdlib_uuid_preload()

from .upstream_compat import install_all_upstream_compat_patches

logger = logging.getLogger(__name__)

_BACKGROUND_EXECUTOR: Optional[ProcessPoolExecutor] = None

DEFAULT_BACKGROUND_WORKER_PROCESSES = max(2, min(8, os.cpu_count() or 2))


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
    return asyncio.run(_run_ner_generation_async(payload))


async def _run_ner_generation_async(payload: dict[str, Any]) -> dict[str, Any]:
    ensure_stdlib_uuid_preload()
    from .i18n import t as _t
    from .mock_annotation_generation import build_mock_annotation_processed_data
    from .model_catalog import ANNOTATION_TEST_MODEL_NAME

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

    if payload["model"] == ANNOTATION_TEST_MODEL_NAME:
        _progress_callback(_t("ner.progress.starting", locale=locale), 0.2)
        _progress_callback(_t("ner.generation_completed", locale=locale), 1.0)
        if pending_progress_tasks:
            await asyncio.gather(*list(pending_progress_tasks), return_exceptions=True)
        return {
            "success": True,
            "message": _t("ner.generation_completed", locale=locale),
            "processed_data": build_mock_annotation_processed_data(
                [str(regest_id) for regest_id in payload["regest_ids"]],
                raw_texts=payload.get("synthetic_raw_texts"),
            ),
            "errors": [],
        }

    from ner.scripts.ner_pipeline import run_ner_pipeline

    result = await run_ner_pipeline(
        model=payload["model"],
        provider=payload["provider"],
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
    return asyncio.run(_run_ontology_generation_async(payload))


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

    (
        generated_data,
        pipeline_error,
    ) = await run_generate_ontology_with_unavailable_retries(
        request_data=payload["request_data"],
        model_name=payload["model_name"],
        provider=payload["provider"],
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
        "generated_data": generated_data,
        "pipeline_error": pipeline_error,
    }


async def submit_ner_generation(payload: dict[str, Any]) -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        _get_executor(), _run_ner_generation_sync, payload
    )


async def submit_ontology_generation(payload: dict[str, Any]) -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        _get_executor(),
        _run_ontology_generation_sync,
        payload,
    )
