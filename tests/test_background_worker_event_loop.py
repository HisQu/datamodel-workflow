import asyncio
from collections.abc import Coroutine, Iterator
from typing import Any

import pytest

from src.datamodel_workflow import background_workers


@pytest.fixture(autouse=True)
def close_worker_runner() -> Iterator[None]:
    background_workers._close_worker_asyncio_runner()
    yield
    background_workers._close_worker_asyncio_runner()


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
