"""How the NRESE engine reports NRESE's refusals and silence, and how long it lets a call take
(review rounds 1 and 2 of slice 3), against a fake NRESE: no server needed.

Spec: the port (`ports.py`) and the check outcomes. A query that does not parse is `NotParsed`,
which the rules report as an invalid query; anything else NRESE refuses is the engine's failure,
NRESE's time limit is the run's, and no repository a run may have made outlives it. A call waits
what is left of the run's time, at least a second (rule: every remote call is bounded).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.data.checks.dataset.nrese.engine import NreseEngine, NreseRun
from dmw.data.checks.dataset.ports import NotParsed
from dmw.data.checks.outcomes import CheckCannotRun, RunBudget
from dmw.data.nrese.client import NreseClient, NreseRefusal, NreseUnreachable
from dmw.kernel.checks import CannotRunReason
from dmw.kernel.provider_http import NoAnswer

if TYPE_CHECKING:
    from dmw.data.nrese.client import DatasetScope, NreseReasoning

GRAPH: Final = "http://example.org/fictional/g"


class FakeNrese:
    """Answers every call; a call named in `failures` raises its failure instead."""

    def __init__(self, failures: dict[str, Exception] | None = None) -> None:
        self.failures = failures or {}
        self.created: list[str] = []
        self.deleted: list[str] = []
        self.seconds: list[float] = []

    def _call(self, name: str, seconds: float) -> None:
        self.seconds.append(seconds)
        if name in self.failures:
            raise self.failures[name]

    def create_repository(
        self, repository: str, reasoning: NreseReasoning, *, query_timeout_ms: int, seconds: float
    ) -> None:
        del reasoning, query_timeout_ms
        self.created.append(repository)
        self._call("create", seconds)

    def delete_repository(self, repository: str, seconds: float) -> None:
        del seconds
        self.deleted.append(repository)

    def send_statements(
        self,
        repository: str,
        n_quads: bytes,
        *,
        replace: bool,
        seconds: float,
        preserve_labels: bool = False,
    ) -> None:
        del repository, n_quads, replace, preserve_labels
        self._call("send", seconds)

    def remove_graph(self, repository: str, graph: str, seconds: float) -> None:
        del repository, graph
        self._call("remove", seconds)

    def query(
        self, repository: str, query: str, scope: DatasetScope, *, accept: str, seconds: float
    ) -> bytes:
        del repository, query, scope, accept
        self._call("query", seconds)
        return b'{"head": {"vars": []}, "boolean": true}'


def _run(fake: FakeNrese, *, now: float = 0.0, deadline: float = 100.0) -> NreseRun:
    engine = NreseEngine(cast("NreseClient", fake), build="fake", query_timeout_ms=30_000)
    budget = RunBudget(deadline=deadline, clock=lambda: now, maximum_run_seconds=100.0)
    return engine.open_run(budget)


def _refusal(status: int, problem: str) -> NreseRefusal:
    return NreseRefusal(status, problem, f"fictional {problem}", None)


def test_a_query_nrese_cannot_parse_is_not_parsed() -> None:
    run = _run(FakeNrese({"query": _refusal(400, "bad-request")}))

    with pytest.raises(NotParsed):
        run.query("ASK {", (GRAPH,), (), maximum=10)


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (_refusal(400, "bad-request"), CannotRunReason.ENGINE_FAILED),
        (_refusal(503, "plain-text"), CannotRunReason.ENGINE_FAILED),
        (_refusal(408, "timeout"), CannotRunReason.TIME_LIMIT_EXCEEDED),
        (
            NreseUnreachable(NoAnswer("TimeoutError", timed_out=True)),
            CannotRunReason.TIME_LIMIT_EXCEEDED,
        ),
        (NreseUnreachable(NoAnswer("URLError", timed_out=False)), CannotRunReason.ENGINE_FAILED),
    ],
    ids=["refused write", "plain-text 503", "NRESE's time limit", "no answer in time", "no answer"],
)
def test_a_write_nrese_refuses_or_leaves_unanswered_is_the_engines_failure(
    failure: Exception, reason: CannotRunReason
) -> None:
    run = _run(FakeNrese({"send": failure}))

    with pytest.raises(CheckCannotRun) as stopped:
        run.materialise(GRAPH, (f"<{GRAPH}#a> <{GRAPH}#p> <{GRAPH}#b>",))

    assert stopped.value.reason is reason


def test_a_question_past_nreses_memory_budget_is_too_large_to_hold_not_a_failure() -> None:
    """Spec: http-api, query failures: 413 for "the query's memory past `budgets.query_memory`".
    The same query is refused again, so the reason is not one a rerun can change."""
    run = _run(FakeNrese({"query": _refusal(413, "query-memory")}))

    with pytest.raises(CheckCannotRun) as stopped:
        run.query("SELECT * {}", (GRAPH,), (), maximum=10)

    assert stopped.value.reason is CannotRunReason.RESULT_TOO_LARGE
    assert not stopped.value.reason.is_transient


def test_a_derivation_rule_past_nreses_memory_budget_is_an_inference_too_large() -> None:
    """A derivation rule is a step of the closure (`derivation.py`): its refusal is the
    closure's, and every check that reads the closure says so."""
    run = _run(FakeNrese({"query": _refusal(413, "query-memory")}))

    with pytest.raises(CheckCannotRun) as stopped:
        run.construct("CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }", (GRAPH,))

    assert stopped.value.reason is CannotRunReason.INFERENCE_TOO_LARGE
    assert not stopped.value.reason.is_transient


def test_a_classification_answer_nrese_does_not_document_is_refused_as_unexpected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spec: http-api "Classification" names the JSON's fields; an answer without them is
    never read as a classification."""
    client = NreseClient("http://127.0.0.1:9", token=None, response_limit_bytes=1024)
    monkeypatch.setattr(NreseClient, "_send", lambda *_, **__: b'{"profile": "OWL 2 DL"}')

    with pytest.raises(NreseRefusal) as refused:
        client.classification("fictional", 1.0)

    assert refused.value.problem == "unexpected-answer"


def test_a_store_whose_creation_went_unanswered_is_deleted() -> None:
    fake = FakeNrese({"create": NreseUnreachable(NoAnswer("TimeoutError", timed_out=True))})

    with pytest.raises(CheckCannotRun):
        _run(fake)

    assert fake.deleted == fake.created
    assert len(fake.created) == 1


@pytest.mark.parametrize(
    ("now", "waited"), [(70.0, 30.0), (99.5, 1.0), (150.0, 1.0)], ids=["left", "least", "past"]
)
def test_a_call_waits_the_runs_time_left_and_at_least_a_second(now: float, waited: float) -> None:
    fake = FakeNrese()
    run = _run(fake, now=now)
    fake.seconds.clear()

    run.query("ASK {}", (GRAPH,), (), maximum=10)

    assert fake.seconds == [waited]
