"""Erasing the knowledge data a set of Runs recorded, as part of erasing those Runs (F158 part
3, Johannes, 3 Nov: "remove the failed example of 3/1482 from existance and that that workflow
run ever ran"). Module C decides which Runs; this module owns their results.

A result goes with its record, its curation decisions and its two named graphs in the
knowledge store (the store is the record's queryable copy, K-6). What keeps the results is
named and never erased: a dataset version that holds one (a release is published data), or a
result of another Run in the same lineage (a correction or a later reading built on them).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.data.knowledge.domain.lineages import lineage_of
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import ResultKey

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.curation import ExtractionRecord
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.kernel.ids import ProjectId, ThreadId


@dataclass(frozen=True, slots=True, kw_only=True)
class RunResults:
    """What the Runs recorded as knowledge data, and what keeps it."""

    results: tuple[str, ...]
    """Their results, by result key, oldest first."""
    released: tuple[str, ...]
    """The dataset versions (`<dataset>/<number>`) that hold one of them."""
    built_on: tuple[str, ...]
    """Results of other Runs in their lineages, by result key."""

    @property
    def kept(self) -> bool:
        return bool(self.released or self.built_on)


@final
class ResultErasure:
    __slots__ = ("_context",)

    def __init__(self, context: KnowledgeContext) -> None:
        self._context = context

    async def results_of_runs(
        self, project_id: ProjectId, thread_ids: Sequence[ThreadId]
    ) -> RunResults:
        records = self._context.records
        await records.ensure_ready()
        own = await records.extractions.list_of_threads(project_id, thread_ids)
        return await self._kept(project_id, own)

    async def erase(self, project_id: ProjectId, results: Sequence[str]) -> int:
        """Erase exactly these results of the project, their records, then their two graphs;
        how many records went. What keeps them is read again first: a release or a lineage
        result made since its caller's check refuses it (`ILLEGAL_STATE_TRANSITION`, nothing
        erased). Both go under the store's rebuild lock, which `ensure_in_store` takes to
        write a lost graph back, so no reader brings one back (Sol delta S14). The graphs'
        names come from the keys, so running it again erases what is left of them, also once
        the records went."""
        records = self._context.records
        await records.ensure_ready()
        keys = [ResultKey.parse(key) for key in results]
        found = await records.extractions.find_many(keys)
        own = [record for record in found if record.facts.project_id == str(project_id)]
        kept = await self._kept(project_id, own)
        if kept.kept:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "Something now keeps these results; none was erased.",
                details={"releases": list(kept.released), "built_on": list(kept.built_on)},
            )
        others = {str(record.facts.key) for record in found if record not in own}
        iris = self._context.iris
        async with self._context.graph_rebuilds:
            await records.extractions.delete([record.facts.key for record in own])
            # Dropped, not emptied: an empty graph would still name the Run's result.
            await self._context.store.drop_graphs(
                [
                    graph
                    for key in keys
                    if str(key) not in others
                    for graph in (iris.extraction(key), iris.provenance_graph(key))
                ]
            )
        return len(own)

    async def _kept(self, project_id: ProjectId, own: Sequence[ExtractionRecord]) -> RunResults:
        """The project's results, and what keeps them: releases holding one, other Runs'
        results in their lineages."""
        records = self._context.records
        own_keys = {str(record.facts.key) for record in own}
        lineages = sorted({lineage for record in own if (lineage := lineage_of(record.facts))})
        built_on = sorted(
            {
                str(other.facts.key)
                for lineage in lineages
                for other in await records.extractions.list_of_lineage(project_id, lineage)
                if str(other.facts.key) not in own_keys
            }
        )
        held = await records.versions.holding([record.facts.key for record in own]) if own else []
        return RunResults(
            results=tuple(str(record.facts.key) for record in own),
            released=tuple(f"{v.release.dataset_id}/{v.release.number}" for v in held),
            built_on=tuple(built_on),
        )
