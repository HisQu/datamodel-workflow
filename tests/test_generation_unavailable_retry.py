import pytest

import src.datamodel_workflow.generation_retry as retry_module


def test_transient_unavailable_detection_matches_provider_errors():
    assert retry_module.is_transient_generation_unavailable_error(
        "503 UNAVAILABLE: model is overloaded, please try again later"
    )
    assert retry_module.is_transient_generation_unavailable_error(
        "Service unavailable due to high demand"
    )


def test_transient_unavailable_detection_ignores_non_transient_errors():
    assert not retry_module.is_transient_generation_unavailable_error(
        "Validation failed: missing required field"
    )
    assert not retry_module.is_transient_generation_unavailable_error(None)


@pytest.mark.asyncio
async def test_retry_wrapper_recovers_after_transient_payload_error(monkeypatch):
    attempts = {"count": 0}

    async def _fake_generator(**_kwargs):
        attempts["count"] += 1
        if attempts["count"] == 1:
            return {
                "status": "error",
                "message": "503 UNAVAILABLE: backend overloaded",
            }
        return {
            "result": {
                "explanation": "ok",
                "tbox": "t",
                "abox": "a",
            }
        }

    async def _no_sleep(_seconds: float):
        return None

    monkeypatch.setattr(retry_module.asyncio, "sleep", _no_sleep)
    progress_updates = []

    def _progress_callback(step: str, percent: float):
        progress_updates.append((step, percent))

    (
        generated_data,
        pipeline_error,
    ) = await retry_module.run_generate_ontology_with_unavailable_retries(
        request_data={"regID": "10900765"},
        model_name="gemini-2.5-pro",
        provider="google",
        locale="en",
        progress_callback=_progress_callback,
        max_attempts=3,
        base_delay_seconds=0.0,
        generator=_fake_generator,
    )

    assert pipeline_error is None
    assert generated_data is not None
    assert generated_data["tbox"] == "t"
    assert attempts["count"] == 2
    assert any("retrying" in step.lower() for step, _ in progress_updates)


@pytest.mark.asyncio
async def test_retry_wrapper_retries_exception_and_recovers(monkeypatch):
    attempts = {"count": 0}

    async def _fake_generator(**_kwargs):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("503 UNAVAILABLE from provider")
        return {
            "result": {
                "explanation": "ok",
                "tbox": "t",
                "abox": "a",
            }
        }

    async def _no_sleep(_seconds: float):
        return None

    monkeypatch.setattr(retry_module.asyncio, "sleep", _no_sleep)

    (
        generated_data,
        pipeline_error,
    ) = await retry_module.run_generate_ontology_with_unavailable_retries(
        request_data={"regID": "10204170"},
        model_name="gemini-2.5-pro",
        provider="google",
        max_attempts=3,
        base_delay_seconds=0.0,
        generator=_fake_generator,
    )

    assert pipeline_error is None
    assert generated_data is not None
    assert attempts["count"] == 2


@pytest.mark.asyncio
async def test_retry_wrapper_does_not_retry_non_transient_payload_error(monkeypatch):
    attempts = {"count": 0}

    async def _fake_generator(**_kwargs):
        attempts["count"] += 1
        return {
            "status": "error",
            "message": "Validation failed: malformed response",
        }

    async def _no_sleep(_seconds: float):
        return None

    monkeypatch.setattr(retry_module.asyncio, "sleep", _no_sleep)

    (
        generated_data,
        pipeline_error,
    ) = await retry_module.run_generate_ontology_with_unavailable_retries(
        request_data={"regID": "10100003"},
        model_name="gemini-2.5-pro",
        provider="google",
        locale="en",
        max_attempts=3,
        base_delay_seconds=0.0,
        generator=_fake_generator,
    )

    assert generated_data is None
    assert pipeline_error == "Validation failed: malformed response"
    assert attempts["count"] == 1


@pytest.mark.asyncio
async def test_retry_wrapper_retries_on_opa_stage2_response_failure(monkeypatch):
    attempts = {"count": 0}

    async def _fake_generator(**_kwargs):
        attempts["count"] += 1
        if attempts["count"] == 1:
            return {
                "success": False,
                "message": "Failed to get OWL conversion response.",
            }
        return {
            "result": {
                "explanation": "ok",
                "tbox": "t",
                "abox": "a",
            }
        }

    async def _no_sleep(_seconds: float):
        return None

    monkeypatch.setattr(retry_module.asyncio, "sleep", _no_sleep)

    (
        generated_data,
        pipeline_error,
    ) = await retry_module.run_generate_ontology_with_unavailable_retries(
        request_data={"regID": "10204170"},
        model_name="gemini-2.5-pro",
        provider="google",
        max_attempts=3,
        base_delay_seconds=0.0,
        generator=_fake_generator,
    )

    assert pipeline_error is None
    assert generated_data is not None
    assert generated_data["tbox"] == "t"
    assert attempts["count"] == 2
