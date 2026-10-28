"""Build knowledge data (module D) from its configuration: the check engine (M2) and the
data side with its store (M6)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.data.checks.outcomes import CheckLimits
from dmw.data.knowledge.module import KnowledgeData, build_knowledge_data

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from datetime import datetime
    from pathlib import Path

    from dmw.data.knowledge.researchspace.ports import (
        ResearchSpaceConfigurator,
        ResearchSpaceRuntime,
    )
    from dmw.kernel.config import CheckSettings, DataSettings
    from dmw.kernel.persistence.ports import DatabaseConnection


@dataclass(frozen=True, slots=True)
class DataModule:
    check_engine: EmbeddedCheckEngine
    """Module B receives it at composition, through the kernel's check contract."""
    knowledge: KnowledgeData
    """Extraction results, datasets and exports; module C records Thread outputs here."""


@asynccontextmanager
async def open_data_module(
    settings: DataSettings,
    connection: DatabaseConnection,
    *,
    now: Callable[[], datetime],
    store_directory: Path | None,
    researchspace_adapters: tuple[ResearchSpaceConfigurator, ResearchSpaceRuntime] | None = None,
) -> AsyncIterator[DataModule]:
    """The module with its check engine and knowledge store running; both stopped when the
    context ends. The store lives in `store_directory` (the configured
    `data.knowledge.store_directory`), or in memory for `None` (tests)."""
    module = DataModule(
        check_engine=build_check_engine(settings.checks),
        knowledge=build_knowledge_data(
            settings,
            connection,
            now=now,
            store_directory=store_directory,
            researchspace_adapters=researchspace_adapters,
        ),
    )
    module.check_engine.start()
    try:
        await module.knowledge.store.start()
        try:
            yield module
        finally:
            await module.knowledge.store.stop()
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
            maximum_checks_per_run=settings.maximum_checks_per_run,
        ),
        shacl_engine=settings.shacl_engine,
        reasoning_profile=settings.reasoning_profile,
        maximum_concurrent_runs=settings.maximum_concurrent_runs,
    )
