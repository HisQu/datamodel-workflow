"""The NRESE engine's one known difference from the embedded engine below the port, stated so
that it cannot be forgotten: a blank node two store graphs share is one node on the embedded
engine and two on NRESE, which breaks the port's one label space (`ports.py`). It closes when
NRESE keeps a payload's labels (announced for v1.5.2): the engine already asks for that, so
this test then fails, and the label translation and the import contract
`nrese-engine-not-selectable` go with it (orchestrator, 19 Dec).

Opt-in like the contract tests: DMW_TEST_NRESE_ROOT names a disposable NRESE server.
"""

from __future__ import annotations

import os
import time
from typing import TYPE_CHECKING, Final

import pytest

from dmw.data.checks.dataset.embedded.engine import EmbeddedEngine
from dmw.data.checks.dataset.nrese.engine import NreseEngine
from dmw.data.checks.outcomes import RunBudget
from dmw.data.nrese.client import NreseClient
from dmw.data.rdf_answers import SolutionTable
from dmw.kernel.config import ShaclEngineName

if TYPE_CHECKING:
    from dmw.data.checks.dataset.ports import RdfEngine

ROOT: Final = os.environ.get("DMW_TEST_NRESE_ROOT")
EX: Final = "http://example.org/fictional/"
JOINED: Final = (
    f"SELECT ?x WHERE {{ GRAPH <{EX}g1> {{ ?x <{EX}p> <{EX}one> }} "
    f"GRAPH <{EX}g2> {{ ?x <{EX}p> <{EX}two> }} }}"
)


def _joined_rows(engine: RdfEngine) -> int:
    budget = RunBudget(deadline=time.monotonic() + 60, clock=time.monotonic, maximum_run_seconds=60)
    run = engine.open_run(budget)
    try:
        run.materialise(f"{EX}g1", (f"_:shared <{EX}p> <{EX}one>",))
        run.materialise(f"{EX}g2", (f"_:shared <{EX}p> <{EX}two>",))
        answer = run.query(JOINED, (), (f"{EX}g1", f"{EX}g2"), maximum=10)
    finally:
        run.close()
    assert isinstance(answer, SolutionTable)
    return len(answer.rows)


def test_a_blank_node_two_graphs_share_is_joined_on_the_embedded_engine_only() -> None:
    if not ROOT:
        pytest.skip("Set DMW_TEST_NRESE_ROOT to a disposable NRESE server of the pinned commit")
    client = NreseClient(ROOT, token=None, response_limit_bytes=16 * 1024 * 1024)
    nrese = NreseEngine(client, build=client.build(30.0).version, query_timeout_ms=30_000)

    assert _joined_rows(EmbeddedEngine(ShaclEngineName.PYSHACL_OXIGRAPH)) == 1
    assert _joined_rows(nrese) == 0
