"""The web container lets a connector's tool output upload stream through up to the server's own
cap (F2, 3 Nov 2026): "Embed the corpus" uploads RG's `corpus-vectors/1` records, about 964 MB,
as one PUT to `threads.tools.upload_path`, while every other request keeps the 65 MiB that the
largest corpus import needs. Fictional paths only."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[3]
# Without its comments, which name locations in prose.
NGINX: Final = re.sub(
    r"#[^\n]*", "", (ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
)
DEFAULTS: Final = tomllib.loads(
    (ROOT / "server" / "src" / "dmw" / "kernel" / "configuration_defaults.toml").read_text(
        encoding="utf-8"
    )
)
TOOLS: Final = DEFAULTS["threads"]["tools"]
HOSTING: Final = DEFAULTS["content"]["hosting"]
TURN: Final = "01a15e50-0000-7000-8000-00000000c0de"
UNITS: Final = 1024


def _locations() -> list[tuple[str, dict[str, str]]]:
    """Each `location` of the web container: its match and its directives."""
    found = []
    for match, body in re.findall(r"location\s+([^{]+?)\s*\{([^}]*)\}", NGINX):
        directives = {}
        for line in body.split(";"):
            parts = line.split()
            if parts:
                directives[parts[0]] = " ".join(parts[1:])
        found.append((match, directives))
    return found


def _location_for(path: str) -> tuple[str, dict[str, str]]:
    """The location nginx picks for `path`: the first matching regex, else the longest prefix."""
    locations = _locations()
    for match, directives in locations:
        if match.startswith("~ ") and re.search(match.removeprefix("~ "), path):
            return match, directives
    prefixes = [
        (match, directives)
        for match, directives in locations
        if not match.startswith("~") and path.startswith(match)
    ]
    return max(prefixes, key=lambda found: len(found[0]))


def _bytes(size: str) -> int:
    match = re.fullmatch(r"(\d+)([km]?)", size)
    assert match is not None, size
    return int(match[1]) * {"": 1, "k": UNITS, "m": UNITS * UNITS}[match[2]]


def _seconds(value: str) -> int:
    assert value.endswith("s"), value
    return int(value.removesuffix("s"))


def _server_level(directive: str) -> str:
    """A directive of the `server` block itself, outside every location."""
    outside = re.sub(r"location\s+[^{]+?\{[^}]*\}", "", NGINX)
    values: list[str] = re.findall(rf"^\s*{directive}\s+([^;]+);", outside, flags=re.MULTILINE)
    (value,) = values
    return value


def test_a_tool_output_upload_streams_through_up_to_the_servers_own_cap() -> None:
    # Spec: the orchestrator's brief of 3 Nov, F2: the connector's tool-upload route alone gets
    # a body cap just above the server's streamed-upload cap, request buffering off, and
    # timeouts for a 964 MB transfer over a home uplink.
    streamed = int(TOOLS["maximum_streamed_upload_bytes"])
    match, upload = _location_for(f"{TOOLS['upload_path']}/{TURN}/records")

    assert match == f"{TOOLS['upload_path']}/", "the route has its own location"
    # The body streams to the server, and a turn's file-set reads stream as on /api/.
    streaming = {"proxy_pass": "http://dmw_server", "proxy_request_buffering": "off"}
    assert upload == {**upload, **streaming, "proxy_buffering": "off"}
    # A chunked body streams unbuffered only over HTTP/1.1 to the server (nginx,
    # proxy_request_buffering); the location inherits it from the server block (Sol P1).
    assert upload.get("proxy_http_version", _server_level("proxy_http_version")) == "1.1"
    assert streamed < _bytes(upload["client_max_body_size"]) <= streamed + 8 * UNITS * UNITS
    for timeout in ("client_body_timeout", "proxy_send_timeout", "proxy_read_timeout"):
        assert _seconds(upload[timeout]) >= 300, timeout


def test_a_local_source_upload_streams_through_up_to_the_servers_own_cap() -> None:
    # Spec: content.md D-18: local folder uploads stream unbuffered up to
    # content.hosting.maximum_upload_bytes (1 GiB), with timeouts for slow uplinks.
    maximum = int(HOSTING["maximum_upload_bytes"])
    _match, upload = _location_for(f"/api/corpora/{TURN}/source-imports")

    streaming = {"proxy_pass": "http://dmw_server", "proxy_request_buffering": "off"}
    assert upload == {**upload, **streaming, "proxy_buffering": "off"}
    assert upload.get("proxy_http_version", _server_level("proxy_http_version")) == "1.1"
    assert maximum < _bytes(upload["client_max_body_size"]) <= maximum + 8 * UNITS * UNITS
    for timeout in ("client_body_timeout", "proxy_send_timeout", "proxy_read_timeout"):
        assert _seconds(upload[timeout]) >= 300, timeout


def test_the_deploy_guides_proxy_example_takes_local_source_uploads_up_to_the_same_cap() -> None:
    # Spec: the package contract (point 6): the two proxy examples and the app cap cannot
    # drift silently. docs/deploy.md's host-proxy example lets the route through just above
    # content.hosting.maximum_upload_bytes, as the web container does.
    maximum = int(HOSTING["maximum_upload_bytes"])
    guide = (ROOT / "docs" / "deploy.md").read_text(encoding="utf-8")
    (body,) = re.findall(r"location ~ \^/api/corpora/\[\^/\]\+/source-imports\$ \{([^}]*)\}", guide)
    (cap,) = re.findall(r"client_max_body_size\s+([^;]+);", body)
    _match, container = _location_for(f"/api/corpora/{TURN}/source-imports")

    assert _bytes(cap) == _bytes(container["client_max_body_size"])
    assert maximum < _bytes(cap) <= maximum + 8 * UNITS * UNITS


def test_every_other_request_keeps_the_corpus_imports_cap() -> None:
    # Spec: the same brief: 65m everywhere else (the largest corpus import and its framing).
    assert _bytes(_server_level("client_max_body_size")) == 65 * UNITS * UNITS
    for path in (
        f"/api/threads/{TURN}/entries",
        "/api/connector/tool-uploads",
        "/api/connectors",
        f"/api/projects/{TURN}/sources",
        f"/api/projects/{TURN}/source-imports",
        f"/api/corpora/{TURN}/imports",
        f"/api/corpora/{TURN}/source-imports/extra",
    ):
        match, directives = _location_for(path)
        assert "client_max_body_size" not in directives, (path, match)
