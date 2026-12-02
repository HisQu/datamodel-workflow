"""A local stand-in for a SPARQL 1.1 Graph Store and query endpoint (NRESE, QLever), on
pyoxigraph, for tests and the end-to-end run. Neither NRESE nor QLever is needed.

`PUT /store?graph=<IRI>` replaces a graph (N-Triples body), `GET` reads it, `POST /query`
answers a SPARQL
query as JSON results. With a token, both need `Authorization: Bearer <token>`. One server
thread owns the store, since pyoxigraph objects may not change threads.

Run alone: `python -m tests.data.knowledge.graph_store_stand_in --port 7878 [--token T]`.
"""

from __future__ import annotations

import argparse
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import TYPE_CHECKING, Final, override
from urllib.parse import parse_qs, urlsplit

import pyoxigraph

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from types import TracebackType

STORE_PATH: Final = "/store"
QUERY_PATH: Final = "/query"


class _Server(HTTPServer):
    def __init__(self, port: int, token: str | None) -> None:
        super().__init__(("127.0.0.1", port), _Handler)
        self.token = token
        self.store: pyoxigraph.Store | None = None
        self.puts: list[str] = []
        self.deletes: list[str] = []

    def opened(self) -> pyoxigraph.Store:
        if self.store is None:
            self.store = pyoxigraph.Store()
        return self.store


class _Handler(BaseHTTPRequestHandler):
    server: _Server

    @override
    def log_message(self, format: str, *args: object) -> None:
        return

    def do_PUT(self) -> None:
        parts = urlsplit(self.path)
        graph = parse_qs(parts.query).get("graph", [None])[0]
        if not self._authorised() or parts.path != STORE_PATH or graph is None:
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        store = self.server.opened()
        name = pyoxigraph.NamedNode(graph)
        existed = store.contains_named_graph(name)
        if existed:
            store.remove_graph(name)
        store.add_graph(name)
        store.load(body, pyoxigraph.RdfFormat.N_TRIPLES, to_graph=name)
        self.server.puts.append(graph)
        self._answer(HTTPStatus.NO_CONTENT if existed else HTTPStatus.CREATED, b"", "text/plain")

    def do_DELETE(self) -> None:
        parts = urlsplit(self.path)
        graph = parse_qs(parts.query).get("graph", [None])[0]
        if not self._authorised() or parts.path != STORE_PATH or graph is None:
            return
        store = self.server.opened()
        name = pyoxigraph.NamedNode(graph)
        if not store.contains_named_graph(name):
            self._answer(HTTPStatus.NOT_FOUND, b"", "text/plain")
            return
        store.remove_graph(name)
        self.server.deletes.append(graph)
        self._answer(HTTPStatus.NO_CONTENT, b"", "text/plain")

    def do_GET(self) -> None:
        parts = urlsplit(self.path)
        graph = parse_qs(parts.query).get("graph", [None])[0]
        if not self._authorised() or parts.path != STORE_PATH or graph is None:
            return
        store = self.server.opened()
        name = pyoxigraph.NamedNode(graph)
        if not store.contains_named_graph(name):
            self._answer(HTTPStatus.NOT_FOUND, b"", "text/plain")
            return
        body = store.dump(format=pyoxigraph.RdfFormat.N_TRIPLES, from_graph=name) or b""
        self._answer(HTTPStatus.OK, body, "application/n-triples")

    def do_POST(self) -> None:
        if not self._authorised() or urlsplit(self.path).path != QUERY_PATH:
            return
        query = self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode()
        answer = self.server.opened().query(query, use_default_graph_as_union=True)
        if isinstance(answer, pyoxigraph.QuerySolutions):
            variables = [variable.value for variable in answer.variables]
            rows = [
                {name: str(solution[name]) for name in variables if solution[name] is not None}
                for solution in answer
            ]
            body = compact_json_text({"variables": variables, "rows": rows}).encode()
        else:
            body = compact_json_text({"boolean": bool(answer)}).encode()
        self._answer(HTTPStatus.OK, body, "application/json")

    def _authorised(self) -> bool:
        token = self.server.token
        if token is None or self.headers.get("Authorization") == f"Bearer {token}":
            return True
        self._answer(HTTPStatus.UNAUTHORIZED, b"", "text/plain")
        return False

    def _answer(self, status: HTTPStatus, body: bytes, media_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class GraphStoreStandIn:
    """The stand-in on a background thread, as a context manager. Port 0 binds one the system
    picks, which `endpoint` reads back: a port probed free beforehand can be taken by another
    xdist worker before the stand-in binds it."""

    def __init__(self, port: int, *, token: str | None) -> None:
        self._server = _Server(port, token)
        self._thread = threading.Thread(target=self._serve, name="graph-store-stand-in")

    @property
    def endpoint(self) -> str:
        return f"http://127.0.0.1:{self._server.server_port}{STORE_PATH}"

    @property
    def query_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_port}{QUERY_PATH}"

    @property
    def puts(self) -> list[str]:
        return list(self._server.puts)

    @property
    def deletes(self) -> list[str]:
        return list(self._server.deletes)

    def __enter__(self) -> GraphStoreStandIn:
        self._thread.start()
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._server.shutdown()
        self._thread.join()
        self._server.server_close()

    def _serve(self) -> None:
        self._server.serve_forever(poll_interval=0.05)
        self._server.store = None  # freed on the thread that used it


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--token", default=None)
    arguments = parser.parse_args()
    server = _Server(arguments.port, arguments.token)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.store = None
        server.server_close()


if __name__ == "__main__":
    main()
