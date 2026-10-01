"""Apply a recipe to documents through the ordinary prepare and start ports."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from datamodel_workflow.core.source import SourceDocument

from .models import AutomationPolicy, PreparedRun, Recipe


@dataclass(frozen=True)
class BatchPorts[Result]:
    prepare: Callable[
        [Recipe, tuple[SourceDocument, ...], AutomationPolicy], Awaitable[PreparedRun]
    ]
    start: Callable[[PreparedRun], Awaitable[Result]]
    validate_prepared: Callable[[tuple[PreparedRun, ...]], Awaitable[None]] | None = (
        None
    )


@dataclass(frozen=True)
class BatchService[Result]:
    ports: BatchPorts[Result]

    async def start_batch(
        self,
        recipe: Recipe,
        documents: tuple[SourceDocument, ...],
        automation: AutomationPolicy,
    ) -> tuple[Result, ...]:
        prepared = [
            await self.ports.prepare(recipe, (document,), automation)
            for document in documents
        ]
        if self.ports.validate_prepared is not None:
            await self.ports.validate_prepared(tuple(prepared))
        return tuple([await self.ports.start(run) for run in prepared])
