import asyncio
from collections.abc import Coroutine, Iterator
from concurrent.futures.process import BrokenProcessPool
from typing import Any

import pytest

from src.datamodel_workflow import background_workers


@pytest.fixture(autouse=True)
def close_worker_runner() -> Iterator[None]:
    background_workers._close_worker_asyncio_runner()
    background_workers.shutdown_background_workers()
    yield
    background_workers._close_worker_asyncio_runner()
    background_workers.shutdown_background_workers()


def test_worker_jobs_reuse_one_event_loop() -> None:
    async def current_loop() -> asyncio.AbstractEventLoop:
        return asyncio.get_running_loop()

    first = background_workers._run_on_worker_event_loop(current_loop())
    second = background_workers._run_on_worker_event_loop(current_loop())

    assert first is second


@pytest.mark.parametrize(
    ("entrypoint_name", "coroutine_name"),
    [
        ("_run_ner_generation_sync", "_run_ner_generation_async"),
        ("_run_ontology_generation_sync", "_run_ontology_generation_async"),
    ],
)
def test_sync_worker_entrypoints_use_persistent_runner(
    monkeypatch: pytest.MonkeyPatch,
    entrypoint_name: str,
    coroutine_name: str,
) -> None:
    payload = {"job": coroutine_name}
    expected = {"handled": coroutine_name}
    observed: list[Coroutine[Any, Any, dict[str, Any]]] = []

    async def fake_worker(
        received_payload: dict[str, Any],
    ) -> dict[str, Any]:
        assert received_payload is payload
        return expected

    def fake_run(
        coroutine: Coroutine[Any, Any, dict[str, Any]],
    ) -> dict[str, Any]:
        observed.append(coroutine)
        return background_workers._get_worker_asyncio_runner().run(coroutine)

    monkeypatch.setattr(background_workers, coroutine_name, fake_worker)
    monkeypatch.setattr(background_workers, "_run_on_worker_event_loop", fake_run)

    result = getattr(background_workers, entrypoint_name)(payload)

    assert result is expected
    assert len(observed) == 1


@pytest.mark.asyncio
async def test_ner_submission_recreates_a_crashed_executor_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first_executor = object()
    replacement_executor = object()
    executors = iter((first_executor, replacement_executor))
    observed_executors: list[object] = []
    replacements = 0

    def fake_get_executor() -> object:
        return next(executors)

    def fake_replace_executor() -> None:
        nonlocal replacements
        replacements += 1

    async def fake_run_worker_job(
        executor: object,
        worker: object,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        del worker, payload
        observed_executors.append(executor)
        if len(observed_executors) == 1:
            raise BrokenProcessPool("worker exited")
        return {"success": True}

    monkeypatch.setattr(background_workers, "_get_ner_executor", fake_get_executor)
    monkeypatch.setattr(
        background_workers, "_replace_broken_ner_executor", fake_replace_executor
    )
    monkeypatch.setattr(background_workers, "_run_worker_job", fake_run_worker_job)

    result = await background_workers.submit_ner_generation({"job": "ner"})

    assert result == {"success": True}
    assert observed_executors == [first_executor, replacement_executor]
    assert replacements == 1
