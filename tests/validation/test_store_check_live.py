"""DMW's validator against a real store that implements dmw-store-check/1 (e.g. NRESE).

Opt in with `--store-check-url http://127.0.0.1:<port>`; loopback stores only. Every
check runs in the store: the local executor refuses to evaluate SHACL or queries.
"""

from collections.abc import Iterator
from urllib.parse import urlsplit

import httpx
import pytest

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.runtime import store_check
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.models import ExpectedAnswer, RdfTerm
from tests.support.store_check import OWL_CLASS, cq, local, value

pytestmark = pytest.mark.integration

SCOPE = ThreadScope(project_id="one", owner_id="alice")
DISJOINT = "<http://www.w3.org/2002/07/owl#disjointWith>"


@pytest.fixture
def url(request: pytest.FixtureRequest) -> str:
    base = request.config.getoption("--store-check-url")
    if not base:
        pytest.skip("requires --store-check-url pointing to a loopback store")
    parsed = urlsplit(base)
    assert parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "::1"}
    return base


@pytest.fixture
def session() -> Iterator[httpx.Client]:
    with httpx.Client(trust_env=False) as client:
        yield client


def selection(url, session, **options):
    return store_check.store_selection(
        url, SCOPE, profile="owl2-rl", session=session, **options
    )


def test_the_store_answers_every_check_and_dmw_binds_the_evidence(url, session):
    report = run_check(
        value(
            cq(
                "named", "ASK { ?s a <urn:Person> }", ExpectedAnswer("review", ask=True)
            ),
            cq(
                "rows",
                "SELECT ?s WHERE { ?s a <urn:Person> }",
                ExpectedAnswer("review", rows=({"s": RdfTerm("uri", "urn:one")},)),
            ),
        ),
        bounded_executor=local,
        store_selection=selection(url, session, require_reasoning=True),
    )
    evidence = {item.operation: item for item in report.store_evidence}
    assert set(evidence) == {"shacl", "query", "reasoning"}, report.store_evidence
    for item in report.store_evidence:
        assert item.outcome.status == "passed", item
        assert item.complete
        assert item.build_id
    assert evidence["shacl"].shacl_conforms is True
    assert evidence["reasoning"].logical_consistent is True
    assert not report.blocking, report


def test_a_wrong_expectation_is_caught_by_dmw_not_by_the_store(url, session):
    report = run_check(
        value(
            cq(
                "named",
                "ASK { ?s a <urn:Person> }",
                ExpectedAnswer("review", ask=False),
            )
        ),
        bounded_executor=local,
        store_selection=selection(url, session),
    )
    query = next(item for item in report.store_evidence if item.operation == "query")
    assert query.outcome.status == "passed" and query.observed_ask is True
    assert report.blocking


def test_an_inconsistent_model_fails_the_reasoning_check(url, session):
    schema = (
        f"<urn:Person> a {OWL_CLASS} . <urn:Place> a {OWL_CLASS} . "
        f"<urn:Person> {DISJOINT} <urn:Place> ."
    )
    report = run_check(
        value(data="<urn:one> a <urn:Person> , <urn:Place> .", schema=schema),
        bounded_executor=local,
        store_selection=selection(url, session, require_reasoning=True),
    )
    reasoning = next(
        item for item in report.store_evidence if item.operation == "reasoning"
    )
    assert reasoning.logical_consistent is False
    assert reasoning.code == "validation.store.logical_failure"
