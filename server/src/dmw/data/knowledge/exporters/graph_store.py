"""Push to a SPARQL 1.1 Graph Store HTTP Protocol endpoint (K-7): `PUT ?graph=<IRI>` per
named graph, N-Triples bodies. Works with NRESE (`/dataset/data`), QLever (its server URL,
with `ACCESS_TOKEN` and `PERSIST_UPDATES`), the Oxigraph server (`/store`) and Fuseki.

A `PUT` replaces the graph, so exporting again leaves the same state. The protocol and the
token are `graph_store_client.py`'s.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Literal, final

from dmw.data.knowledge.domain.exports import GraphReceipt
from dmw.data.knowledge.exporters.graph_store_client import GraphStoreClient
from dmw.data.knowledge.graphs.comparison import comparison_digest
from dmw.kernel.digests import sha256_digest
from dmw.kernel.rdf import canonical_n_triples

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.exporters.ports import ExportPackage
    from dmw.kernel.config import GraphStoreTargetSettings
    from dmw.kernel.rdf import Iri, Quad


@final
class GraphStoreExporter:
    __slots__ = ("_client", "_title")

    def __init__(self, settings: GraphStoreTargetSettings, *, timeout_seconds: int) -> None:
        self._client = GraphStoreClient(settings, timeout_seconds=timeout_seconds)
        self._title = settings.title

    @property
    def target_id(self) -> str:
        return self._client.target_id

    @property
    def title(self) -> str:
        return self._title

    @property
    def kind(self) -> Literal["graph_store"]:
        return "graph_store"

    async def read_back(self, graphs: Sequence[Iri]) -> dict[str, str | None]:
        return {graph.value: await self._digest_of(graph) for graph in graphs}

    async def export(self, package: ExportPackage) -> tuple[GraphReceipt, ...]:
        receipts: list[GraphReceipt] = []
        for graph, quads in sorted(package.graphs.items()):
            receipt = await self._put(graph, quads)
            held = await self._digest_of(graph)
            receipts.append(receipt.model_copy(update={"read_back": held}))
        return tuple(receipts)

    async def _digest_of(self, graph: Iri) -> str | None:
        """The graph as the target holds it, by value; `None` if it cannot be read."""
        held = await self._client.read(graph)
        return await asyncio.to_thread(comparison_digest, held) if held is not None else None

    async def _put(self, graph: Iri, quads: tuple[Quad, ...]) -> GraphReceipt:
        body = await asyncio.to_thread(canonical_n_triples, quads)
        status = await self._client.replace(graph, body)
        return GraphReceipt(
            graph=graph.value,
            digest=sha256_digest(body),
            triples=body.count(b"\n"),
            status=status,
        )
