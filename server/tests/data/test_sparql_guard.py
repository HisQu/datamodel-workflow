"""The one SPARQL guard: its answers on the shared edge cases, the knowledge store's `select`
on the same cases, and what pyoxigraph itself does with `SERVICE` (fictional endpoints on
this machine only)."""

from __future__ import annotations

import http.server
import threading
from contextlib import contextmanager, suppress
from typing import TYPE_CHECKING, override

import pyoxigraph
import pytest
import pytest_asyncio

from dmw.data.knowledge.store.oxigraph_store import OxigraphKnowledgeStore
from dmw.data.sparql_guard import federation_problem
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.rdf import Iri
from tests.data.sparql_guard_cases import ENDPOINT, GUARD_CASES, GuardCase

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

_CASES = [pytest.param(case, id=case.name) for case in GUARD_CASES]
_LET_THROUGH = [pytest.param(case, id=case.name) for case in GUARD_CASES if not case.refused]


@pytest_asyncio.fixture
async def store() -> AsyncIterator[OxigraphKnowledgeStore]:
    store = OxigraphKnowledgeStore(None)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@pytest.mark.parametrize("case", _CASES)
def test_guard_refuses_service_and_escapes_but_reads_no_data(case: GuardCase) -> None:
    assert (federation_problem(case.query, "The query") is not None) is case.refused


@pytest.mark.asyncio
@pytest.mark.parametrize("case", _CASES)
async def test_knowledge_store_select_uses_the_one_guard(
    store: OxigraphKnowledgeStore, case: GuardCase
) -> None:
    graphs = [Iri("urn:fictional:graph")]
    if not case.refused:
        await store.select(case.query, graphs=graphs, maximum_solutions=10)
        return
    with pytest.raises(DmwError) as refused:
        await store.select(case.query, graphs=graphs, maximum_solutions=10)
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.message == federation_problem(case.query, "The query")


@pytest.mark.parametrize(
    ("name", "requests"), [("SERVICE", 1), ("\\u escape", 0), ("\\U escape", 0)]
)
def test_pyoxigraph_follows_service_but_reads_an_escaped_keyword_as_a_syntax_error(
    name: str, requests: int
) -> None:
    """Settles F-1 of the one-owner audit for pyoxigraph 0.5: an escaped `SERVICE`
    outside strings and IRIs is not decoded, so it never calls out. The guard refuses it
    anyway: SPARQL allows the decoding, and another engine or version may do it."""
    (case,) = (case for case in GUARD_CASES if case.name == name)
    assert _requests_made(case.query) == requests


@pytest.mark.parametrize("case", _LET_THROUGH)
def test_no_query_the_guard_lets_through_calls_out(case: GuardCase) -> None:
    assert _requests_made(case.query) == 0


def _requests_made(query: str) -> int:
    with _recording_endpoint() as (endpoint, requests):
        with suppress(OSError, SyntaxError):
            pyoxigraph.Store().query(query.replace(ENDPOINT, endpoint))
        return len(requests)


@contextmanager
def _recording_endpoint() -> Iterator[tuple[str, list[str]]]:
    """A SPARQL endpoint on 127.0.0.1 that records each request and answers 500."""
    requests: list[str] = []

    class Recorder(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self._record()

        def do_POST(self) -> None:
            self._record()

        def _record(self) -> None:
            requests.append(self.path)
            self.send_response(500)
            self.end_headers()

        @override
        def log_message(self, format: str, *args: object) -> None:
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Recorder)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/sparql", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
