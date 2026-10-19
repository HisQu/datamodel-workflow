"""Build knowledge data (module D) from its configuration. In M2 it holds the check engine."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.data.checks.outcomes import CheckLimits

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.kernel.config import CheckSettings, DataSettings


@dataclass(frozen=True, slots=True)
class DataModule:
    check_engine: EmbeddedCheckEngine
    """Module B receives it at composition, through the kernel's check contract."""


def build_data_module(settings: DataSettings) -> DataModule:
    """The module over the embedded engine, not yet started. Does no I/O."""
    return DataModule(check_engine=build_check_engine(settings.checks))


@asynccontextmanager
async def open_data_module(settings: DataSettings) -> AsyncIterator[DataModule]:
    """The module with its check engine running; stopped when the context ends."""
    module = build_data_module(settings)
    module.check_engine.start()
    try:
        yield module
    finally:
        await module.check_engine.stop()


def build_check_engine(settings: CheckSettings) -> EmbeddedCheckEngine:
    """The engine, not yet started: it runs checks between `start` and `stop`."""
    return EmbeddedCheckEngine(
        CheckLimits(
            maximum_input_triples=settings.maximum_input_triples,
            maximum_inferred_triples=settings.maximum_inferred_triples,
            maximum_run_seconds=settings.maximum_run_seconds,
            maximum_query_solutions=settings.maximum_query_solutions,
            maximum_findings_per_check=settings.maximum_findings_per_check,
        ),
        maximum_concurrent_runs=settings.maximum_concurrent_runs,
    )
