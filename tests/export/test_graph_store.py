"""HTTP credentials/redirect bounds are independent of store compatibility."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from io import BytesIO
from unittest.mock import Mock

import pytest
import requests
from urllib3.response import HTTPResponse

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.export.config import GraphStoreConfig
from datamodel_workflow.runtime.graph_store import GraphStoreDestination
from datamodel_workflow.export.serialization import immutable_graph
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ValidationPolicy,
)
from tests.support.export import rdf


def response(status=204, content=b""):
    result = requests.Response()
    result.status_code = status
    result.raw = HTTPResponse(
        body=BytesIO(content), preload_content=False, status=status
    )
    return result


@pytest.mark.asyncio
async def test_write_headers_are_explicit_no_redirects_and_injected_session_is_not_closed():
    session = Mock(spec=requests.Session)
    session.put.return_value = response()
    sink = GraphStoreDestination(
        GraphStoreConfig(
            "instance-1", "https://store.test/data", "https://store.test/query"
        ),
        session=session,
        headers={"Authorization": "Bearer synthetic-secret"},
        bounded_executor=run_bounded,
    )
    graph = immutable_graph(
        "data",
        rdf("fixture.ttl", '<urn:test:s> <urn:test:p> "exact" .'),
        identity={"release": "r1"},
        max_triples=100,
    )
    await sink.replace(graph)
    _args, values = session.put.call_args
    assert values["allow_redirects"] is False
    assert values["headers"]["Authorization"] == "Bearer synthetic-secret"
    assert values["params"] == {"graph": graph.descriptor.graph_iri}
    assert "synthetic-secret" not in repr(values["params"])
    sink.close()
    session.close.assert_not_called()


@pytest.mark.asyncio
async def test_redirect_is_rejected_without_following_credentials():
    session = Mock(spec=requests.Session)
    session.put.return_value = response(status=307)
    sink = GraphStoreDestination(
        GraphStoreConfig(
            "instance-1", "https://store.test/data", "https://store.test/query"
        ),
        session=session,
        headers={"Authorization": "Bearer synthetic-secret"},
        bounded_executor=run_bounded,
    )
    graph = immutable_graph(
        "data",
        rdf("fixture.ttl", '<urn:test:s> <urn:test:p> "exact" .'),
        identity={"release": "r1"},
        max_triples=100,
    )
    with pytest.raises(InvalidRequest) as failure:
        await sink.replace(graph)
    assert failure.value.code == "export.graph_store.write_redirect"
    assert session.put.call_count == 1
    assert session.put.call_args.args == ("https://store.test/data",)
    assert session.put.call_args.kwargs["allow_redirects"] is False
    assert session.put.call_args.kwargs["params"] == {
        "graph": graph.descriptor.graph_iri
    }
    session.post.assert_not_called()


@pytest.mark.asyncio
async def test_bounded_release_query_rejects_service_before_http():
    session = Mock(spec=requests.Session)
    sink = GraphStoreDestination(
        GraphStoreConfig(
            "instance-1", "https://store.test/data", "https://store.test/query"
        ),
        session=session,
        bounded_executor=run_bounded,
    )
    cq = CompetencyQuestion(
        "unsafe",
        "Untrusted recipe text",
        "fixture",
        "r1",
        "machines",
        "corpus",
        "ASK { SERVICE <https://external.test/sparql> { ?s ?p ?o } }",
    )
    result = await sink.check_cq(
        cq, "urn:dmw:test:checked-graph", ValidationPolicy(max_seconds=20)
    )
    assert result.execution.status == "unavailable"
    session.post.assert_not_called()


def test_destination_identity_pins_endpoint_but_not_rotated_credentials():
    config = GraphStoreConfig(
        "instance-1", "https://store.test/data", "https://store.test/query"
    )
    first = GraphStoreDestination(
        config, headers={"Authorization": "Bearer first"}, bounded_executor=run_bounded
    )
    rotated = GraphStoreDestination(
        config,
        headers={"Authorization": "Bearer rotated"},
        bounded_executor=run_bounded,
    )
    moved = GraphStoreDestination(
        GraphStoreConfig(
            "instance-2", "https://new.test/data", "https://new.test/query"
        ),
        bounded_executor=run_bounded,
    )
    try:
        assert first.configuration_sha256 == rotated.configuration_sha256
        assert first.configuration_sha256 != moved.configuration_sha256
    finally:
        first.close()
        rotated.close()
        moved.close()
