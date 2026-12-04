"""The SPARQL 1.1 Graph Store HTTP Protocol for one configured target: read, replace and
delete one named graph, N-Triples bodies (K-7). The dataset exporter and the ResearchSpace
runtime (K-13) both send through it.

The bearer token goes only into the request header: never into a record, a problem or a
log line.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Literal, final
from urllib.parse import quote

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.provider_http import NoAnswer, OutwardRequest, ProviderHttp

if TYPE_CHECKING:
    from dmw.kernel.config import GraphStoreTargetSettings
    from dmw.kernel.rdf import Iri

N_TRIPLES_MEDIA_TYPE: Final = "application/n-triples"
_WRITTEN: Final = frozenset({200, 201, 204})
_DELETED: Final = _WRITTEN | {404}
"""A graph the target does not hold is already gone."""
_MOST_GRAPH_BYTES: Final = 1024 * 1024 * 1024
"""The largest graph read back (1 GiB, as `content.maximum_upload_bytes`); a larger one
counts as unread."""


@final
class GraphStoreClient:
    __slots__ = ("_http", "_settings")

    def __init__(self, settings: GraphStoreTargetSettings, *, timeout_seconds: int) -> None:
        self._settings = settings
        self._http = ProviderHttp(
            provider=f"The export target '{settings.id}'",
            timeout_seconds=timeout_seconds,
            response_limit_bytes=_MOST_GRAPH_BYTES,
        )

    @property
    def target_id(self) -> str:
        return self._settings.id

    async def read(self, graph: Iri) -> bytes | None:
        """The graph's N-Triples as the target holds it; `None` if it cannot be read."""
        answer = await self._http.exchange(_graph_store_request(self._settings, graph, "GET"))
        if isinstance(answer, NoAnswer) or not answer.succeeded or answer.body_failure:
            return None
        return answer.body

    async def replace(self, graph: Iri, n_triples: bytes) -> int:
        """PUT the graph; the target's status. `export_target_failed` if it refuses."""
        return await self._send(graph, "PUT", n_triples, _WRITTEN)

    async def delete(self, graph: Iri) -> None:
        await self._send(graph, "DELETE", None, _DELETED)

    async def _send(
        self,
        graph: Iri,
        method: Literal["PUT", "DELETE"],
        body: bytes | None,
        accepted: frozenset[int],
    ) -> int:
        answer = await self._http.exchange(
            _graph_store_request(self._settings, graph, method, body), read_body=False
        )
        if isinstance(answer, NoAnswer):
            raise self._failed(graph, status=None, reason=answer.error)
        if answer.status not in accepted:
            raise self._failed(graph, status=answer.status, reason="refused")
        return answer.status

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


def _graph_store_request(
    settings: GraphStoreTargetSettings,
    graph: Iri,
    method: Literal["GET", "PUT", "DELETE"],
    body: bytes | None = None,
) -> OutwardRequest:
    headers: dict[str, str] = {}
    if method == "GET":
        headers["Accept"] = N_TRIPLES_MEDIA_TYPE
    if body is not None:
        headers["Content-Type"] = f"{N_TRIPLES_MEDIA_TYPE}; charset=utf-8"
    token = settings.bearer_token.get_secret_value()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return OutwardRequest(
        method, f"{settings.endpoint}?graph={quote(graph.value, safe='')}", headers, body
    )
