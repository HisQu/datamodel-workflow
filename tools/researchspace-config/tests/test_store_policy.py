"""The store gateway protects published graphs without running QLever."""

import importlib.util
import io
import json
from email.message import Message
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock, patch
from urllib.parse import urlencode

import pytest

SPEC = importlib.util.spec_from_file_location(
    "store_policy", Path(__file__).resolve().parents[1] / "stack" / "store.py"
)
assert SPEC is not None and SPEC.loader is not None
store = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(store)

PROTECTED = "http://127.0.0.1:8000/id/"
APP_GRAPH = "http://www.researchspace.org/fictional/config"
TRIPLE = '<urn:fictional:subject> <urn:fictional:predicate> "fictional" .'
APP_UPDATE = f"INSERT DATA {{ GRAPH <{APP_GRAPH}> {{ {TRIPLE} }} }}"
PROTECTED_UPDATE = f"INSERT DATA {{ GRAPH <{PROTECTED}x> {{ {TRIPLE} }} }}"


def decision(update: str) -> str | None:
    """Check an update with the fictional published prefix."""
    return cast(
        str | None,
        store.write_decision(
            "POST", "", "application/sparql-update", update.encode(), (PROTECTED,)
        ),
    )


@pytest.mark.parametrize(
    "update",
    [
        APP_UPDATE,
        f"DROP GRAPH <{APP_GRAPH}>",
        f"CLEAR SILENT GRAPH <{APP_GRAPH}>",
        f"CREATE GRAPH <{APP_GRAPH}>",
        f"LOAD <https://fictional.example/data> INTO GRAPH <{APP_GRAPH}>",
        f"COPY GRAPH <{APP_GRAPH}> TO GRAPH <urn:fictional:other>",
        f"MOVE <urn:fictional:other> TO <{APP_GRAPH}>",
        f"ADD GRAPH <{APP_GRAPH}> TO GRAPH <urn:fictional:other>",
        f"DELETE {{ {TRIPLE} }} INSERT {{ {TRIPLE} }} WHERE {{ ?s ?p ?o }}",
        f"INSERT DATA {{ {TRIPLE} }}",
        "DELETE WHERE { ?s ?p ?o }",
        f"WITH <{APP_GRAPH}> DELETE {{ ?s ?p ?o }} WHERE {{ ?s ?p ?o }}",
        f"INSERT {{ {TRIPLE} }} USING <{APP_GRAPH}> WHERE {{ ?s ?p ?o }}",
        "DELETE { ?s ?p ?o } WHERE { ?s ?p ?o FILTER(?o < 42) }",
        f"PREFIX rs: <{APP_GRAPH}/> INSERT DATA {{ GRAPH rs:config {{ {TRIPLE} }} }}",
        f"BASE <{APP_GRAPH}/> INSERT DATA {{ GRAPH <local#part> {{ {TRIPLE} }} }}",
        f"INSERT DATA {{ GRAPH <{APP_GRAPH}#fragment> {{ {TRIPLE} }} }}",
        f"# GRAPH <{PROTECTED}x>\n{APP_UPDATE} # DROP ALL",
        f"{APP_UPDATE}; PREFIX rs: <{APP_GRAPH}/> DROP GRAPH rs:other;",
    ],
)
def test_allowed_updates(update: str) -> None:
    assert decision(update) is None


@pytest.mark.parametrize("quote", ['"', "'", '"""', "'''"])
def test_literals_do_not_define_graph_targets(quote: str) -> None:
    text = f"GRAPH <{PROTECTED}x> # DROP ALL; GRAPH ?g"
    assert (
        decision(f"INSERT DATA {{ <urn:fictional:s> <urn:fictional:p> {quote}{text}{quote} }}")
        is None
    )


@pytest.mark.parametrize(
    "update",
    [
        PROTECTED_UPDATE,
        f"PREFIX dmw: <{PROTECTED}> INSERT DATA {{ GRAPH dmw:x {{ {TRIPLE} }} }}",
        f"PREFIX : <{PROTECTED}> INSERT DATA {{ GRAPH :x {{ {TRIPLE} }} }}",
        f"BASE <{PROTECTED}> INSERT DATA {{ GRAPH <x> {{ {TRIPLE} }} }}",
        f"BASE <{PROTECTED}nested/> DROP GRAPH <../x>",
        f"BASE <{PROTECTED}> PREFIX dmw: <relative/> DROP GRAPH dmw:x",
        f"WITH <{PROTECTED}x> DELETE {{ ?s ?p ?o }} WHERE {{ ?s ?p ?o }}",
        f"INSERT {{ {TRIPLE} }} USING <{PROTECTED}x> WHERE {{ ?s ?p ?o }}",
        f"INSERT {{ {TRIPLE} }} USING NAMED <{PROTECTED}x> WHERE {{ ?s ?p ?o }}",
        f"LOAD <https://fictional.example/data> INTO GRAPH <{PROTECTED}x>",
        f"COPY GRAPH <{APP_GRAPH}> TO GRAPH <{PROTECTED}x>",
        f"MOVE GRAPH <{PROTECTED}x> TO GRAPH <{APP_GRAPH}>",
        f"ADD GRAPH <{APP_GRAPH}> TO GRAPH <{PROTECTED}x>",
        f"CREATE GRAPH <{PROTECTED}x>",
        f"DROP GRAPH <{PROTECTED}x#fragment>",
        r"DROP GRAPH <http://127.0.0.1:8000/\u0069d/x>",
        f"{APP_UPDATE}; {PROTECTED_UPDATE}",
    ],
)
def test_protected_graph_targets_are_refused(update: str) -> None:
    assert decision(update) == "protected_graph"


@pytest.mark.parametrize("variable", ["?g", "$g"])
@pytest.mark.parametrize(
    "template",
    [
        "DELETE {{ GRAPH {variable} {{ ?s ?p ?o }} }} WHERE {{ ?s ?p ?o }}",
        "INSERT {{ ?s ?p ?o }} WHERE {{ GRAPH {variable} {{ ?s ?p ?o }} }}",
    ],
)
def test_variable_graphs_are_refused(variable: str, template: str) -> None:
    assert decision(template.format(variable=variable)) == "variable_graph"


@pytest.mark.parametrize("command", ["LOAD", "CLEAR", "DROP", "ADD", "MOVE", "COPY", "CREATE"])
@pytest.mark.parametrize("target", ["ALL", "NAMED", "DEFAULT"])
def test_implicit_management_targets_are_refused(command: str, target: str) -> None:
    assert decision(f"{command} {target}") == "implicit_graph"


@pytest.mark.parametrize(
    "update",
    [
        "",
        "not an update",
        "INSERT nonsense",
        "INSERT DATA {",
        "INSERT DATA { ) }",
        "INSERT DATA {} trailing",
        "PREFIX unknown: INSERT DATA {}",
        f"INSERT DATA {{ GRAPH unknown:graph {{ {TRIPLE} }} }}",
        'INSERT DATA { <urn:fictional:s> <urn:fictional:p> "unfinished }',
        "LOAD <https://fictional.example/data>",
        "DROP GRAPH <relative>",
        "INSERT DATA { <urn:fictional:s> missing:predicate <urn:fictional:o> }",
    ],
)
def test_unparsable_updates_fail_closed(update: str) -> None:
    assert decision(update) == "unparsable_update"


def test_form_and_url_update_parameters() -> None:
    for update, expected in [(APP_UPDATE, None), (PROTECTED_UPDATE, "protected_graph")]:
        encoded = urlencode({"update": update})
        assert (
            store.write_decision(
                "POST",
                "",
                "application/x-www-form-urlencoded; charset=UTF-8",
                encoded.encode(),
                (PROTECTED,),
            )
            == expected
        )
        assert store.write_decision("POST", encoded, "", b"", (PROTECTED,)) == expected
    duplicate = urlencode([("update", APP_UPDATE), ("update", PROTECTED_UPDATE)])
    assert store.write_decision("POST", duplicate, "", b"", (PROTECTED,)) == "unparsable_update"


@pytest.mark.parametrize("method", ["PUT", "DELETE", "POST"])
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        (urlencode({"graph": APP_GRAPH}), None),
        (urlencode({"graph": PROTECTED + "x"}), "protected_graph"),
        ("default", "explicit_graph_required"),
        ("", "explicit_graph_required"),
        ("graph=", "explicit_graph_required"),
        ("graph=relative", "unparsable_update"),
        (urlencode({"graph": APP_GRAPH, "default": ""}), "explicit_graph_required"),
        (urlencode([("graph", APP_GRAPH), ("graph", PROTECTED + "x")]), "explicit_graph_required"),
    ],
)
def test_graph_store_requires_an_explicit_unprotected_graph(
    method: str,
    query: str,
    expected: str | None,
) -> None:
    assert (
        store.write_decision(method, query, "text/turtle", TRIPLE.encode(), (PROTECTED,))
        == expected
    )


def test_custom_prefixes_and_invalid_encoding() -> None:
    assert (
        store.write_decision(
            "POST",
            "",
            "application/sparql-update",
            APP_UPDATE.encode(),
            (PROTECTED, APP_GRAPH),
        )
        == "protected_graph"
    )
    assert (
        store.write_decision("POST", "", "application/sparql-update", b"\xff", (PROTECTED,))
        == "unparsable_update"
    )
    assert (
        store.write_decision("PATCH", "", "text/plain", b"fictional", (PROTECTED,))
        == "unparsable_update"
    )


@pytest.mark.parametrize("method", ["PUT", "DELETE", "POST"])
def test_ambiguous_update_and_graph_store_transports_are_refused(method: str) -> None:
    assert (
        store.write_decision(
            method,
            urlencode({"graph": PROTECTED + "x"}),
            "application/sparql-update",
            f"INSERT DATA {{ {TRIPLE} }}".encode(),
            (PROTECTED,),
        )
        == "unparsable_update"
    )


@pytest.mark.parametrize(
    ("authorization", "expected"),
    [
        ("Bearer fictional-rs-trial-token", "publisher"),
        ("Bearer fictional-rs-app-token", "app"),
        (None, "reader"),
        ("Bearer fictional-unknown", "reader"),
        ("Basic fictional", "reader"),
    ],
)
def test_caller_classes(authorization: str | None, expected: str) -> None:
    assert store.caller_class(authorization) == expected


@pytest.mark.parametrize(
    ("credential", "method", "body", "expected_status"),
    [
        ("fictional-rs-trial-token", "POST", PROTECTED_UPDATE, 200),
        ("fictional-rs-app-token", "POST", PROTECTED_UPDATE, 403),
        ("fictional-rs-app-token", "POST", APP_UPDATE, 200),
        (None, "POST", APP_UPDATE, 401),
        ("fictional-unknown", "POST", APP_UPDATE, 401),
        (None, "GET", "", 200),
        ("fictional-rs-app-token", "GET", "", 200),
    ],
)
def test_gateway_enforces_policy_before_forwarding(
    credential: str | None,
    method: str,
    body: str,
    expected_status: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = store.Handler.__new__(store.Handler)
    handler.command = method
    handler.path = "/"
    handler.headers = Message()
    handler.headers["Content-Length"] = str(len(body.encode()))
    handler.headers["Content-Type"] = "application/sparql-update" if body else ""
    if credential:
        handler.headers["Authorization"] = "Bearer " + credential
    handler.rfile = io.BytesIO(body.encode())
    handler.wfile = io.BytesIO()
    handler.send_response = MagicMock()
    handler.send_header = MagicMock()
    handler.end_headers = MagicMock()
    monkeypatch.setattr(store, "PROTECTED_PREFIXES", (PROTECTED,))
    monkeypatch.setattr(store, "DIRTY", 0.0)
    response = MagicMock(code=200, headers={})
    response.read.return_value = b"fictional response"
    response.__enter__.return_value = response
    with patch.object(store.urllib.request, "urlopen", return_value=response) as forward:
        handler.forward()
        handler.send_response.assert_called_once_with(expected_status)
        if expected_status == 200:
            request = forward.call_args.args[0]
            assert request.get_header("Authorization") == "Bearer fictional-rs-trial-token"
            assert bool(store.DIRTY) == (method == "POST")
        else:
            forward.assert_not_called()
            assert store.DIRTY == 0.0
            assert json.loads(handler.wfile.getvalue())["error"] == "protected_graph"


@pytest.mark.parametrize(
    ("method", "query", "media", "body", "expected"),
    [
        ("GET", urlencode({"update": APP_UPDATE}), "", b"", True),
        ("POST", "", "application/x-www-form-urlencoded", b"update=", True),
        ("POST", "", "application/sparql-query", b"SELECT * WHERE { ?s ?p ?o }", False),
        ("POST", "", "application/x-www-form-urlencoded", b"query=ASK%7B%7D", False),
        ("GET", "cmd=stats", "", b"", False),
        ("POST", "", "text/plain", b"fictional", True),
        ("POST", "", "application/sparql-query", PROTECTED_UPDATE.encode(), True),
        ("GET", urlencode({"query": PROTECTED_UPDATE}), "", b"", True),
        ("POST", "", "application/sparql-query", b"PREFIX f: <urn:fictional:> SELECT * {}", False),
        ("POST", "", "application/sparql-query", b"# fictional\nASK {}", False),
    ],
)
def test_mutation_transports(
    method: str,
    query: str,
    media: str,
    body: bytes,
    expected: bool,
) -> None:
    assert store.is_mutation(method, query, media, body) == expected
