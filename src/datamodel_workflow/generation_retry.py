from __future__ import annotations

import asyncio
import logging
import os
from typing import Any, Awaitable, Callable, Dict, Optional

from opa.generation_methods import generate_ontology_snippet

from .i18n import t as _t
from .ontology_contracts import (
    OntologyGenerationAttempt,
    OntologyGenerationOutcome,
    normalize_ontology_generation_payload,
)

logger = logging.getLogger(__name__)

DEFAULT_ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS = 3
DEFAULT_ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS = 2.0


def _parse_max_attempts() -> int:
    try:
        return max(
            1,
            int(
                os.getenv(
                    "ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS",
                    str(DEFAULT_ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS),
                )
            ),
        )
    except ValueError:
        return DEFAULT_ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS


def _parse_base_delay_seconds() -> float:
    try:
        return max(
            0.0,
            float(
                os.getenv(
                    "ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS",
                    str(DEFAULT_ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS),
                )
            ),
        )
    except ValueError:
        return DEFAULT_ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS


ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS = _parse_max_attempts()
ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS = _parse_base_delay_seconds()


def is_transient_generation_unavailable_error(message: Optional[str]) -> bool:
    if not message:
        return False

    lowered = message.lower()
    transient_markers = (
        "503",
        "unavailable",
        "service unavailable",
        "high demand",
        "resource exhausted",
        "try again later",
        "temporarily unavailable",
        "backend error",
        "failed to get owl conversion response",
        "failed to get final owl code from assistant",
        "failed to get ontology modeling response",
        "failed to get initial ontology modeling response",
    )
    return any(marker in lowered for marker in transient_markers)


async def run_generate_ontology_with_unavailable_retries(
    *,
    request_data: Dict[str, Any],
    model_name: str,
    locale: str = "de",
    progress_callback: Optional[Callable[[str, float], None]] = None,
    max_attempts: int = ONTOLOGY_UNAVAILABLE_MAX_ATTEMPTS,
    base_delay_seconds: float = ONTOLOGY_UNAVAILABLE_BASE_DELAY_SECONDS,
    generator: Callable[..., Awaitable[Any]] = generate_ontology_snippet,
    sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
    transient_error_detector: Callable[[Optional[str]], bool] = (
        is_transient_generation_unavailable_error
    ),
    retry_progress_message_factory: Optional[Callable[[int, int], str]] = None,
    final_failure_message: Optional[str] = None,
) -> OntologyGenerationOutcome:
    """Run OPA with transient retries while retaining every observed artifact.

    :return: Typed terminal outcome with successful data or failure diagnostics.
    """
    attempts = max(1, max_attempts)
    progress_message_factory = retry_progress_message_factory or (
        lambda next_attempt, total_attempts: _t(
            "ontology.model_temporarily_unavailable_retrying",
            locale=locale,
            next_attempt=next_attempt,
            total_attempts=total_attempts,
        )
    )
    failure_message = final_failure_message or _t(
        "ontology.generation_failed_after_retries",
        locale=locale,
    )

    attempt_records: list[OntologyGenerationAttempt] = []
    for attempt in range(1, attempts + 1):
        try:
            raw_result = await generator(
                data=request_data,
                model_name=model_name,
                progress_callback=progress_callback,
            )
            outcome = normalize_ontology_generation_payload(raw_result)
            pipeline_error = outcome.error
            attempt_diagnostics = dict(outcome.diagnostics)
            if outcome.data is not None:
                attempt_diagnostics.update(
                    {
                        "stagePrompts": {
                            stage: prompts.model_dump()
                            for stage, prompts in outcome.data.stage_prompts.items()
                        },
                        "promptTokenReport": outcome.data.prompt_token_report,
                        "providerRunMetadata": outcome.data.provider_run_metadata,
                        "contextExampleProvenance": (
                            outcome.data.context_example_provenance
                        ),
                    }
                )
            attempt_records.append(
                OntologyGenerationAttempt(
                    attempt=attempt,
                    success=outcome.data is not None and not pipeline_error,
                    error=pipeline_error,
                    diagnostics=attempt_diagnostics,
                )
            )
            if not pipeline_error:
                return outcome.model_copy(update={"attempts": attempt_records})

            if transient_error_detector(pipeline_error) and attempt < attempts:
                delay = base_delay_seconds * attempt
                logger.warning(
                    "Transient ontology generation unavailability, retry %s/%s in %.1fs: %s",
                    attempt,
                    attempts,
                    delay,
                    pipeline_error,
                )
                if progress_callback:
                    progress_callback(
                        progress_message_factory(attempt + 1, attempts),
                        55.0,
                    )
                await sleep(delay)
                continue

            logger.error("Ontology generation pipeline error: %s", pipeline_error)
            return outcome.model_copy(update={"attempts": attempt_records})
        except Exception as exc:
            error_message = str(exc)
            attempt_records.append(
                OntologyGenerationAttempt(
                    attempt=attempt,
                    success=False,
                    error=error_message
                    or _t("ontology.generation_failed", locale=locale),
                )
            )
            if transient_error_detector(error_message) and attempt < attempts:
                delay = base_delay_seconds * attempt
                logger.warning(
                    "Transient ontology generation exception, retry %s/%s in %.1fs: %s",
                    attempt,
                    attempts,
                    delay,
                    error_message,
                )
                if progress_callback:
                    progress_callback(
                        progress_message_factory(attempt + 1, attempts),
                        55.0,
                    )
                await sleep(delay)
                continue
            logger.error("Ontology generation exception: %s", error_message)
            return OntologyGenerationOutcome(
                error=error_message or _t("ontology.generation_failed", locale=locale),
                attempts=attempt_records,
            )

    return OntologyGenerationOutcome(error=failure_message, attempts=attempt_records)
