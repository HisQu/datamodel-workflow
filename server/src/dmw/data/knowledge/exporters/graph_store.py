"""Push to a SPARQL 1.1 Graph Store HTTP Protocol endpoint (K-7): `PUT ?graph=<IRI>` per
named graph, N-Triples bodies. Works with NRESE (`/dataset/data`), QLever (its server URL,
with `ACCESS_TOKEN` and `PERSIST_UPDATES`), the Oxigraph server (`/store`) and Fuseki.

A `PUT` replaces the graph, so exporting again leaves the same state. The bearer token
goes only into the request header: never into a record, a problem or a log line.
"""

from __future__ import annotations

import asyncio
import urllib.error
import urllib.request
from typing import TYPE_CHECKING, Final, Literal, final
from urllib.parse import quote

from dmw.data.knowledge.domain.exports import GraphReceipt
from dmw.data.knowledge.graphs.comparison import comparison_digest
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import canonical_n_triples

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.exporters.ports import ExportPackage
    from dmw.kernel.config import GraphStoreTargetSettings
    from dmw.kernel.rdf import Iri, Quad

N_TRIPLES_MEDIA_TYPE: Final = "application/n-triples"
_ACCEPTED_STATUSES: Final = frozenset({200, 201, 204})


@final
class GraphStoreExporter:
    __slots__ = ("_settings", "_timeout_seconds")

    def __init__(self, settings: GraphStoreTargetSettings, *, timeout_seconds: int) -> None:
        self._settings = settings
        self._timeout_seconds = timeout_seconds

    @property
    def target_id(self) -> str:
        return self._settings.id

    @property
    def title(self) -> str:
        return self._settings.title

    @property
    def kind(self) -> Literal["graph_store"]:
        return "graph_store"

    async def read_back(self, graphs: Sequence[Iri]) -> dict[str, str | None]:
        return {graph.value: await asyncio.to_thread(self._digest_of, graph) for graph in graphs}

    async def export(self, package: ExportPackage) -> tuple[GraphReceipt, ...]:
        receipts: list[GraphReceipt] = []
        for graph, quads in sorted(package.graphs.items()):
            receipt = await asyncio.to_thread(self._put, graph, quads)
            held = await asyncio.to_thread(self._digest_of, graph)
            receipts.append(receipt.model_copy(update={"read_back": held}))
        return tuple(receipts)

    def _digest_of(self, graph: Iri) -> str | None:
        """The graph as the target holds it, by value; `None` if it cannot be read."""
        request = urllib.request.Request(  # noqa: S310 - the endpoint is configured http(s)
            f"{self._settings.endpoint}?graph={quote(graph.value, safe='')}",
            method="GET",
            headers={"Accept": N_TRIPLES_MEDIA_TYPE},
        )
        token = self._settings.bearer_token.get_secret_value()
        if token:
            request.add_unredirected_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:  # noqa: S310
                return comparison_digest(response.read())
        except (urllib.error.URLError, TimeoutError, OSError):
            return None

    def _put(self, graph: Iri, quads: tuple[Quad, ...]) -> GraphReceipt:
        body = canonical_n_triples(quads)
        request = urllib.request.Request(  # noqa: S310 - the endpoint is configured http(s)
            f"{self._settings.endpoint}?graph={quote(graph.value, safe='')}",
            data=body,
            method="PUT",
            headers={"Content-Type": f"{N_TRIPLES_MEDIA_TYPE}; charset=utf-8"},
        )
        token = self._settings.bearer_token.get_secret_value()
        if token:
            request.add_unredirected_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:  # noqa: S310
                status = int(response.status)
        except urllib.error.HTTPError as error:
            status = error.code
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise self._failed(graph, status=None, reason=type(error).__name__) from None
        if status not in _ACCEPTED_STATUSES:
            raise self._failed(graph, status=status, reason="refused")
        return GraphReceipt(
            graph=graph.value,
            digest=sha256_digest(body),
            triples=body.count(b"\n"),
            status=status,
        )

    def _failed(self, graph: Iri, *, status: int | None, reason: str) -> DmwError:
        return DmwError(
            ErrorCode.EXPORT_TARGET_FAILED,
            f"The export target '{self._settings.id}' did not take a graph"
            + (f" (HTTP {status})." if status is not None else f" ({reason})."),
            details={
                "target_id": self._settings.id,
                "graph": graph.value,
                "status": status,
                "reason": reason,
            },
        )
