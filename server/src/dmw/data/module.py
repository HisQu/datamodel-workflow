"""Build knowledge data (module D) from its configuration. In M2 it holds the check engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.data.checks.outcomes import CheckLimits

if TYPE_CHECKING:
    from dmw.kernel.checks import CheckEngine
    from dmw.kernel.config import CheckSettings, DataSettings


@dataclass(frozen=True, slots=True)
class DataModule:
    check_engine: CheckEngine
    """Module B receives it at composition, through the kernel's check contract."""


def build_data_module(settings: DataSettings) -> DataModule:
    """The module over the embedded engine. Does no I/O."""
    return DataModule(check_engine=build_check_engine(settings.checks))


def build_check_engine(settings: CheckSettings) -> EmbeddedCheckEngine:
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
