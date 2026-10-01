"""Transport tests never contact public hosts."""

from __future__ import annotations

import socket
from ipaddress import ip_address
from urllib.parse import urlsplit
from unittest.mock import Mock

import pytest

import datamodel_workflow.datamodel_snapshots.http_rdf as http_rdf
from datamodel_workflow.datamodel_snapshots.linked_data import LinkedDataPolicy


def test_private_or_mixed_dns_results_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    def addresses(*_args: object, **_kwargs: object):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.215.14", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
        ]

    lookup = Mock(side_effect=addresses)
    monkeypatch.setattr(http_rdf.socket, "getaddrinfo", lookup)
    with pytest.raises(http_rdf.LinkedDataRetrievalError):
        http_rdf._public_address("https://public.example/doc")
    lookup.assert_called_once()
    lookup.reset_mock()
    with pytest.raises(http_rdf.LinkedDataRetrievalError):
        http_rdf._public_address("https://user:secret@public.example/doc")
    lookup.assert_not_called()


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/private",
        "http://10.0.0.1/private",
        "http://[::1]/private",
    ],
)
def test_private_literal_address_rejected_without_dns(
    monkeypatch: pytest.MonkeyPatch,
    url: str,
) -> None:
    def unexpected_dns(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("literal IP addresses must not be resolved")

    monkeypatch.setattr(http_rdf.socket, "getaddrinfo", unexpected_dns)
    assert not ip_address(urlsplit(url).hostname).is_global
    with pytest.raises(http_rdf.LinkedDataRetrievalError):
        http_rdf._public_address(url)


def test_public_literal_address_is_pinned_without_dns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_dns(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("literal IP addresses must not be resolved")

    monkeypatch.setattr(http_rdf.socket, "getaddrinfo", unexpected_dns)
    assert http_rdf._public_address("https://8.8.8.8/doc") == (
        "8.8.8.8",
        443,
        "8.8.8.8",
    )


def test_redirect_fragment_removed_and_html_typed_anchor_followed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def get(url: str, **_kwargs: object):
        calls.append(url)
        if len(calls) == 1:
            return 302, {"location": "/landing#Term"}, b""
        if len(calls) == 2:
            return (
                200,
                {"content-type": "text/html"},
                (b'<a href="/vocab.rdf" type="application/rdf+xml">RDF</a>'),
            )
        return 200, {"content-type": "application/rdf+xml"}, b"<rdf:RDF/>"

    monkeypatch.setattr(http_rdf, "_get", get)
    result = http_rdf.fetch_http_rdf(
        "https://public.example/term", LinkedDataPolicy(enabled=True)
    )
    assert calls == [
        "https://public.example/term",
        "https://public.example/landing",
        "https://public.example/vocab.rdf",
    ]
    assert result.requested_url == "https://public.example/term"
    assert result.rdf_format == "xml"


def test_redirect_to_private_host_is_checked_on_next_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def get(url: str, **_kwargs: object):
        nonlocal calls
        calls += 1
        if url.endswith("/start"):
            return 302, {"location": "http://127.0.0.1/private"}, b""
        http_rdf._public_address(url)
        raise AssertionError("private destination must fail before connection")

    monkeypatch.setattr(http_rdf, "_get", get)
    with pytest.raises(http_rdf.LinkedDataRetrievalError):
        http_rdf.fetch_http_rdf(
            "https://public.example/start", LinkedDataPolicy(enabled=True)
        )
    assert calls == 2


def test_text_plain_rdf_extension_uses_existing_xml_parser(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw = b'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"/>'
    monkeypatch.setattr(
        http_rdf,
        "_get",
        lambda *_args, **_kwargs: (
            200,
            {"content-type": "text/plain; charset=utf-8"},
            raw,
        ),
    )
    response = http_rdf.fetch_http_rdf(
        "https://raw.example.org/pinned/schema.rdf",
        LinkedDataPolicy(enabled=True),
    )
    assert response.rdf_format == "xml"
    assert response.raw == raw
