"""Both RDF discovery and export consume the same decoded response limits."""

import gzip
from io import BytesIO
import time
from unittest.mock import Mock

import pytest
from urllib3.response import HTTPResponse

from datamodel_workflow import http_response
from datamodel_workflow.datamodel_snapshots.errors import LinkedDataRetrievalError
from datamodel_workflow.runtime.snapshot_http_rdf import _read_document


@pytest.mark.parametrize("length", ["-1", "nonsense", "1.2"])
def test_malformed_content_length_fails_before_body_read(length):
    response = Mock(headers={"Content-Length": length})
    with pytest.raises(http_response.ResponseReadError) as error:
        http_response.read_http_response(
            response, deadline=time.monotonic() + 10, max_bytes=100
        )
    assert error.value.code == "invalid_length"
    response.read.assert_not_called()
    with pytest.raises(LinkedDataRetrievalError) as mapped_error:
        _read_document(response, deadline=time.monotonic() + 10, max_bytes=100)
    assert isinstance(mapped_error.value.__cause__, http_response.ResponseReadError)
    assert mapped_error.value.__cause__.code == "invalid_length"
    response.read.assert_not_called()


def test_decoded_byte_limit_is_enforced_despite_small_compressed_body():
    compressed = gzip.compress(b"x" * 1000)
    assert len(compressed) < 100
    response = HTTPResponse(
        body=BytesIO(compressed),
        preload_content=False,
        headers={"Content-Encoding": "gzip", "Content-Length": str(len(compressed))},
    )
    try:
        with pytest.raises(http_response.ResponseReadError) as error:
            http_response.read_http_response(
                response, deadline=time.monotonic() + 10, max_bytes=100
            )
        assert error.value.code == "byte_limit"
    finally:
        response.close()


def test_remaining_deadline_decreases_for_each_read(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(http_response.time, "monotonic", lambda: clock[0])
    response = Mock(headers={}, status=200)
    chunks = iter([b"abc", b"def", b""])

    def read(_size, *, decode_content):
        assert decode_content
        clock[0] += 2
        return next(chunks)

    response.read.side_effect = read
    status, _headers, body = http_response.read_http_response(
        response, deadline=110, max_bytes=10
    )
    assert status == 200 and body == b"abcdef"
    assert [
        call.args[0] for call in response.connection.sock.settimeout.call_args_list
    ] == [10, 8, 6]


def test_expired_deadline_prevents_another_read(monkeypatch):
    monkeypatch.setattr(http_response.time, "monotonic", lambda: 3)
    response = Mock(headers={})
    with pytest.raises(http_response.ResponseReadError) as error:
        http_response.read_http_response(response, deadline=3, max_bytes=100)
    assert error.value.code == "deadline"
    response.read.assert_not_called()
