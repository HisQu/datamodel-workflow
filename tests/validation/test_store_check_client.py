"""The store-check HTTP client: protocol requests, echoed replies, transport failures."""

import json

import pytest
import requests

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.runtime import store_check
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.models import ExpectedAnswer
from tests.support.store_check import cq, local, value

SCOPE = ThreadScope(project_id="one", owner_id="alice")
DECLARED = {
    "protocol": "dmw-store-check/1",
    "operations": ["shacl", "query", "reasoning"],
    "profiles": ["owl2-rl"],
    "semantics": ["fake:draft-check/1"],
    "build_id": "fake-store 1",
    "max_seconds": 30.0,
}


class Response:
    def __init__(self, status_code, body):
        self.status_code, self.text = status_code, json.dumps(body)


class FakeStore:
    """Answers the protocol like a conforming store and records every request."""

    def __init__(self, declared=DECLARED, fail=None):
        self.declared, self.fail, self.checks = declared, fail, []

    def request(self, method, url, *, timeout, **kwargs):
        if self.fail is not None:
            raise self.fail
        if method == "GET":
            return Response(200, self.declared)
        body = kwargs["json"]
        self.checks.append(body)
        reply = {
            **{
                key: body[key]
                for key in (
                    "operation",
                    "request_sha256",
                    "scope",
                    "build_id",
                    "semantics_id",
                    "profile",
                    "input_hashes",
                )
            },
            "effective_limits": body["limits"],
            "terminal_status": "completed",
            "complete": True,
        }
        if body["operation"] == "shacl":
            reply |= {
                "shacl_conforms": True,
                "shacl_applicable": True,
                "shacl_meta_validated": True,
            }
        elif body["operation"] == "query":
            reply |= {"observed_ask": True}
        else:
            reply |= {"logical_consistent": True}
        return Response(200, reply)


def test_checks_travel_as_protocol_requests_and_bind_their_replies():
    store = FakeStore()
    selection = store_check.store_selection(
        "http://store.test/",
        SCOPE,
        profile="owl2-rl",
        require_reasoning=True,
        session=store,
    )
    report = run_check(
        value(
            cq("named", "ASK { ?s a <urn:Person> }", ExpectedAnswer("review", ask=True))
        ),
        bounded_executor=local,
        store_selection=selection,
    )
    assert not report.blocking
    assert {item.operation for item in report.store_evidence} == {
        "shacl",
        "query",
        "reasoning",
    }
    assert all(item.outcome.status == "passed" for item in report.store_evidence)
    by_operation = {body["operation"]: body for body in store.checks}
    assert set(by_operation["shacl"]["inputs"]) == {"data", "schema", "shapes"}
    assert by_operation["query"]["inputs"]["query"].startswith("ASK")
    reasoning = by_operation["reasoning"]["inputs"]
    assert "<urn:one>" in reasoning["data"] and "<urn:Person>" in reasoning["schema"]
    assert all(body["protocol"] == "dmw-store-check/1" for body in store.checks)
    assert by_operation["shacl"]["scope"] == {"project_id": "one", "owner_id": "alice"}


def test_a_store_of_another_protocol_or_with_several_semantics_is_refused():
    with pytest.raises(ValueError):
        store_check.fetch_capabilities(
            "http://store.test", session=FakeStore({**DECLARED, "protocol": "other/1"})
        )
    with pytest.raises(ValueError):
        store_check.store_selection(
            "http://store.test",
            SCOPE,
            profile="owl2-rl",
            session=FakeStore({**DECLARED, "semantics": ["a", "b"]}),
        )


@pytest.mark.parametrize(
    ("failure", "raised"),
    [
        (requests.ConnectTimeout(), TimeoutError),
        (requests.ConnectionError(), OSError),
    ],
)
def test_transport_failures_become_the_validators_failure_kinds(failure, raised):
    with pytest.raises(raised):
        store_check.fetch_capabilities(
            "http://store.test", session=FakeStore(fail=failure)
        )


def test_http_errors_are_unavailable_or_invalid_never_answers():
    class Status(FakeStore):
        def __init__(self, status):
            super().__init__()
            self.status = status

        def request(self, method, url, *, timeout, **kwargs):
            return Response(self.status, {"title": "problem"})

    with pytest.raises(OSError):
        store_check.fetch_capabilities("http://store.test", session=Status(503))
    with pytest.raises(ValueError):
        store_check.fetch_capabilities("http://store.test", session=Status(400))
