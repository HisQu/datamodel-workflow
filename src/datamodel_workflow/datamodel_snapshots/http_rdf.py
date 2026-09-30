"""Bounded, anonymous HTTP retrieval pinned to validated public IP addresses."""

from __future__ import annotations

import ipaddress
import socket
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlsplit

import urllib3
from urllib3.response import BaseHTTPResponse


class LinkedDataRetrievalError(ValueError):
    """A document was unavailable or unsafe to retrieve; not an ontology defect."""


@dataclass(frozen=True)
class HttpRdfResponse:
    requested_url: str
    final_url: str
    media_type: str
    rdf_format: str
    raw: bytes


_FORMATS = {
    "text/turtle": "turtle",
    "application/x-turtle": "turtle",
    "application/rdf+xml": "xml",
    "application/n-triples": "nt",
    "text/plain": "nt",
    "application/ld+json": "json-ld",
}
_ACCEPT = ("text/turtle, application/rdf+xml;q=0.9, application/n-triples;q=0.8, "
           "application/ld+json;q=0.7, text/html;q=0.2, */*;q=0.1")


class _Alternates(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in {"link", "a"}:
            return
        values = dict(attrs)
        media = (values.get("type") or "").split(";", 1)[0].lower().strip()
        href = values.get("href")
        typed_link = tag == "a" or "alternate" in (values.get("rel") or "").lower().split()
        if typed_link and media in _FORMATS and href:
            self.urls.append(href)


def _public_address(url: str) -> tuple[str, int, str]:
    parts = urlsplit(url)
    if (parts.scheme not in {"http", "https"} or not parts.hostname
            or parts.username or parts.password or parts.fragment):
        raise LinkedDataRetrievalError("only anonymous HTTP(S) document URLs are allowed")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError as exc:
        raise LinkedDataRetrievalError("document host could not be resolved") from exc
    try:
        literal_ip = ipaddress.ip_address(parts.hostname)
    except ValueError:
        pass
    else:
        if not literal_ip.is_global:
            raise LinkedDataRetrievalError("document host resolves outside the public internet")
        return parts.hostname, port, str(literal_ip)
    try:
        addresses = socket.getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM)
    except (OSError, ValueError) as exc:
        raise LinkedDataRetrievalError("document host could not be resolved") from exc
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise LinkedDataRetrievalError("document host resolves outside the public internet")
    selected = next((item for item in addresses if item[0] == socket.AF_INET), addresses[0])
    return parts.hostname, port, str(selected[4][0])


def _read_document(
    response: BaseHTTPResponse, *, deadline: float, max_bytes: int,
) -> tuple[int, dict[str, str], bytes]:
    """Read exact response bytes within both the header and streaming bounds."""
    headers = {key.lower(): value for key, value in response.headers.items()}
    length = headers.get("content-length")
    if length:
        try:
            if int(length) > max_bytes:
                raise LinkedDataRetrievalError("RDF document exceeds byte limit")
        except ValueError as exc:
            if isinstance(exc, LinkedDataRetrievalError):
                raise
            raise LinkedDataRetrievalError("invalid HTTP Content-Length") from exc
    chunks: list[bytes] = []
    size = 0
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise LinkedDataRetrievalError("HTTP document deadline reached")
        connection = response.connection
        stream_socket = getattr(connection, "sock", None)
        if stream_socket is not None:
            stream_socket.settimeout(remaining)
        chunk = response.read(min(64 * 1024, max_bytes + 1 - size), decode_content=True)
        if not chunk:
            break
        size += len(chunk)
        if size > max_bytes:
            raise LinkedDataRetrievalError("RDF document exceeds byte limit")
        chunks.append(chunk)
    return response.status, headers, b"".join(chunks)


def _get(url: str, *, timeout: float, max_bytes: int) -> tuple[int, dict[str, str], bytes]:
    """Connect to the prevalidated address; never re-resolve in the HTTP stack."""
    hostname, port, ip = _public_address(url)
    parts = urlsplit(url)
    deadline = time.monotonic() + timeout
    pool = (urllib3.HTTPSConnectionPool(
        ip, port=port, assert_hostname=hostname, server_hostname=hostname,
        cert_reqs="CERT_REQUIRED", timeout=urllib3.Timeout(total=timeout),
    ) if parts.scheme == "https" else urllib3.HTTPConnectionPool(
        ip, port=port, timeout=urllib3.Timeout(total=timeout),
    ))
    try:
        target = parts.path or "/"
        if parts.query:
            target += "?" + parts.query
        response = pool.request("GET", target, headers={
            "Host": hostname if port in {80, 443} else f"{hostname}:{port}",
            "Accept": _ACCEPT, "Accept-Encoding": "identity",
            "User-Agent": "datamodel-workflow/1.0 (+https://github.com/HisQu/datamodel-workflow)",
        }, redirect=False, retries=False, preload_content=False)
        try:
            return _read_document(response, deadline=deadline, max_bytes=max_bytes)
        finally:
            response.close()
    except (OSError, urllib3.exceptions.HTTPError) as exc:
        raise LinkedDataRetrievalError(f"HTTP retrieval failed: {type(exc).__name__}") from exc
    finally:
        pool.close()


def _link_alternates(header: str) -> list[str]:
    found: list[str] = []
    for entry in header.split(","):
        if "<" not in entry or ">" not in entry:
            continue
        if "rel=\"alternate\"" not in entry and "rel=alternate" not in entry:
            continue
        if any(f'type="{media}"' in entry or f"type={media}" in entry for media in _FORMATS):
            found.append(entry.split("<", 1)[1].split(">", 1)[0])
    return found


def fetch_http_rdf(url: str, policy: object) -> HttpRdfResponse:
    """Follow checked redirects and an RDF alternate; send no ambient credentials."""
    max_bytes = int(getattr(policy, "max_document_bytes"))
    timeout = float(getattr(policy, "timeout_seconds"))
    max_redirects = int(getattr(policy, "max_redirects"))
    deadline = time.monotonic() + float(getattr(policy, "max_total_seconds", timeout))
    requested = url
    alternates = 0
    redirects = 0
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise LinkedDataRetrievalError("HTTP retrieval deadline reached")
        status, headers, raw = _get(url, timeout=min(timeout, remaining), max_bytes=max_bytes)
        if status in {301, 302, 303, 307, 308}:
            location = headers.get("location")
            if not location or redirects >= max_redirects:
                raise LinkedDataRetrievalError("HTTP redirect limit reached or Location absent")
            url = urldefrag(urljoin(url, location)).url
            redirects += 1
            continue
        if status != 200:
            raise LinkedDataRetrievalError(f"HTTP status {status}")
        media = headers.get("content-type", "").split(";", 1)[0].lower().strip()
        if media in _FORMATS:
            rdf_format = _FORMATS[media]
            if media == "text/plain":
                suffix = urlsplit(url).path.lower()
                if suffix.endswith(".rdf"):
                    rdf_format = "xml"
                elif suffix.endswith(".ttl"):
                    rdf_format = "turtle"
            return HttpRdfResponse(requested, url, media, rdf_format, raw)
        if media in {"text/html", "application/xhtml+xml"} and alternates < 1:
            parser = _Alternates()
            parser.feed(raw.decode("utf-8", errors="replace"))
            candidates = parser.urls + _link_alternates(headers.get("link", ""))
            if candidates:
                url = urldefrag(urljoin(url, candidates[0])).url
                alternates += 1
                continue
        raise LinkedDataRetrievalError(f"no supported RDF representation (media type {media or 'absent'})")
