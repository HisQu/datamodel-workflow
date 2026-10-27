"""The SPARQL 1.1 Graph Store HTTP Protocol for one configured target: read, replace and
delete one named graph, N-Triples bodies (K-7). The dataset exporter and the ResearchSpace
runtime (K-13) both send through it.

The bearer token goes only into the request header: never into a record, a problem or a
log line.
"""

from __future__ import annotations

import asyncio
import urllib.error
import urllib.request
from typing import TYPE_CHECKING, Final, Literal, final
from urllib.parse import quote

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.kernel.config import GraphStoreTargetSettings
    from dmw.kernel.rdf import Iri

N_TRIPLES_MEDIA_TYPE: Final = "application/n-triples"
_WRITTEN: Final = frozenset({200, 201, 204})
_DELETED: Final = _WRITTEN | {404}
"""A graph the target does not hold is already gone."""


@final
class GraphStoreClient:
    __slots__ = ("_settings", "_timeout_seconds")

    def __init__(self, settings: GraphStoreTargetSettings, *, timeout_seconds: int) -> None:
        self._settings = settings
        self._timeout_seconds = timeout_seconds

    @property
    def target_id(self) -> str:
        return self._settings.id

    def read(self, graph: Iri) -> bytes | None:
        """The graph's N-Triples as the target holds it; `None` if it cannot be read."""
        request = self._request(graph, "GET", None)
        request.add_header("Accept", N_TRIPLES_MEDIA_TYPE)
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:  # noqa: S310
                body: bytes = response.read()
                return body
        except (urllib.error.URLError, TimeoutError, OSError):
            return None

    def replace(self, graph: Iri, n_triples: bytes) -> int:
        """PUT the graph; the target's status. `export_target_failed` if it refuses."""
        return self._send(graph, "PUT", n_triples, _WRITTEN)

    async def replace_async(self, graph: Iri, n_triples: bytes) -> None:
        await asyncio.to_thread(self.replace, graph, n_triples)

    async def delete_async(self, graph: Iri) -> None:
        await asyncio.to_thread(self._send, graph, "DELETE", None, _DELETED)

    def _request(
        self, graph: Iri, method: Literal["GET", "PUT", "DELETE"], body: bytes | None
    ) -> urllib.request.Request:
        request = urllib.request.Request(  # noqa: S310 - the endpoint is configured http(s)
            f"{self._settings.endpoint}?graph={quote(graph.value, safe='')}",
            data=body,
            method=method,
        )
        if body is not None:
            request.add_header("Content-Type", f"{N_TRIPLES_MEDIA_TYPE}; charset=utf-8")
        token = self._settings.bearer_token.get_secret_value()
        if token:
            request.add_unredirected_header("Authorization", f"Bearer {token}")
        return request

    def _send(
        self,
        graph: Iri,
        method: Literal["PUT", "DELETE"],
        body: bytes | None,
        accepted: frozenset[int],
    ) -> int:
        try:
            with urllib.request.urlopen(  # noqa: S310 - the endpoint is configured http(s)
                self._request(graph, method, body), timeout=self._timeout_seconds
            ) as response:
                status = int(response.status)
        except urllib.error.HTTPError as error:
            status = error.code
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise self._failed(graph, status=None, reason=type(error).__name__) from None
        if status not in accepted:
            raise self._failed(graph, status=status, reason="refused")
        return status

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
