"""Local QLever gateway. Serialize writes with a complete RDF+text rebuild.

No Docker socket, external URLs or DMW credentials. Only this container's child
process is stopped. Every named graph, including ResearchSpace configuration,
is copied. A failed build leaves the old index and its persisted delta intact.
The publisher may write everything. App writes must name unprotected graphs,
or use ungraphed templates. Unknown callers may only read. Policy errors fail closed.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qs, urljoin, urlsplit

ROOT = Path("/data")
CURRENT = ROOT / "current"
LOCK = threading.RLock()
DIRTY = 0.0
BACKEND = "http://127.0.0.1:7002"
TOKEN = "fictional-rs-trial-token"
APP_TOKEN = "fictional-rs-app-token"
PROTECTED_PREFIXES = tuple(
    prefix.strip()
    for prefix in os.environ.get("DMW_PROTECTED_GRAPH_PREFIXES", "http://127.0.0.1:8000/id/").split(
        ","
    )
    if prefix.strip()
)
RDF_MEDIA = {
    "text/turtle",
    "application/n-triples",
    "application/n-quads",
    "application/trig",
    "application/rdf+xml",
    "application/ld+json",
    "text/n3",
}
LEXER = re.compile(
    r"""\s+|\#[^\r\n]*|<(?:[^<>"{}|^`\\\x00-\x20]|\\u[\da-fA-F]{4}|\\U[\da-fA-F]{8})*>"""
    + r'''|"""(?:[^"\\]|\\.|"(?!""))*"""|\'\'\'(?:[^'\\]|\\.|'(?!''))*\'\'\' '''
    + r"""|"(?:[^"\\\r\n]|\\.)*"|'(?:[^'\\\r\n]|\\.)*' """
    + r"|(?:[^\W\d][\w-]*)?:(?:[\w:.-]|%[\da-fA-F]{2}|\\[_~.!$&'()*+,;=/?#@%\-])*"
    + r"|[?$]\w+|[^\W\d][\w-]*|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|[{}()[\];,.*/+!=<>|&^@-]",
    re.VERBOSE,
)
CHILD: subprocess.Popen[bytes] | None = None


def caller_class(authorization: str | None) -> Literal["publisher", "app", "reader"]:
    """Classify only the gateway's two bearer credentials."""
    scheme, _, credential = (authorization or "").partition(" ")
    if scheme.lower() == "bearer":
        if credential == TOKEN:
            return "publisher"
        if credential == APP_TOKEN:
            return "app"
    return "reader"


def request_fields(query_string: str, content_type: str, body: bytes) -> dict[str, list[str]]:
    """Read URL and form fields without hiding duplicate update parameters."""
    fields = parse_qs(query_string, keep_blank_values=True, encoding="utf-8", errors="strict")
    if content_type == "application/x-www-form-urlencoded":
        for key, values in parse_qs(
            body.decode("utf-8"), keep_blank_values=True, encoding="utf-8", errors="strict"
        ).items():
            fields.setdefault(key, []).extend(values)
    return fields


def is_mutation(method: str, query_string: str, content_type: str, body: bytes) -> bool:
    """Recognise update transports before giving the backend its credential."""
    media = content_type.split(";", 1)[0].strip().lower()
    try:
        fields = request_fields(query_string, media, body)
        queries = fields.get("query", [])
        if media == "application/sparql-query":
            queries = [*queries, body.decode("utf-8")]
        for query in queries:
            parser = UpdatePolicy(query, ())
            parser.prologue()
            if parser.take().upper() not in {"SELECT", "ASK", "CONSTRUCT", "DESCRIBE"}:
                return True
    except (ValueError, UnicodeError):
        return True
    return (
        method in {"PUT", "DELETE", "PATCH"}
        or "update" in fields
        or media == "application/sparql-update"
        or (method == "POST" and media != "application/sparql-query" and "query" not in fields)
    )


class UpdatePolicy:
    """Parse update operations and check every graph reference before forwarding."""

    def __init__(self, update: str, protected_prefixes: tuple[str, ...]) -> None:
        self.tokens: list[str] = []
        offset = 0
        while offset < len(update):
            match = LEXER.match(update, offset)
            if match is None:
                raise ValueError("unparsable_update")
            token = match.group()
            if not token.isspace() and not token.startswith("#"):
                self.tokens.append(token)
            offset = match.end()
        self.index = 0
        self.base = ""
        self.prefixes: dict[str, str] = {}
        self.protected_prefixes = protected_prefixes

    def take(self) -> str:
        """Consume one token, refusing truncated updates."""
        if self.index >= len(self.tokens):
            raise ValueError("unparsable_update")
        token = self.tokens[self.index]
        self.index += 1
        return token

    def accept(self, expected: str) -> bool:
        """Consume an optional case-insensitive keyword or punctuation."""
        if self.index < len(self.tokens) and self.tokens[self.index].upper() == expected:
            self.index += 1
            return True
        return False

    def require(self, expected: str) -> None:
        """Require a grammar token."""
        if not self.accept(expected):
            raise ValueError("unparsable_update")

    def iri(self, token: str) -> str:
        """Expand Unicode escapes, prefixes and relative IRI references."""
        token = re.sub(
            r"\\(?:u([\da-fA-F]{4})|U([\da-fA-F]{8}))",
            lambda match: chr(int(match[1] or match[2], 16)),
            token,
        )
        if token.startswith("<") and token.endswith(">"):
            result = urljoin(self.base, token[1:-1])
        elif ":" in token and not token.startswith(("'", '"', "_:")):
            prefix, local = token.split(":", 1)
            if prefix not in self.prefixes:
                raise ValueError("unparsable_update")
            result = self.prefixes[prefix] + re.sub(r"\\(.)", r"\1", local)
        else:
            raise ValueError("unparsable_update")
        if not urlsplit(result).scheme:
            raise ValueError("unparsable_update")
        return result

    def target(self, token: str) -> None:
        """Refuse variable, implicit and protected graph targets."""
        if token.startswith(("?", "$")):
            raise ValueError("variable_graph")
        if token.upper() in {"ALL", "NAMED", "DEFAULT"}:
            raise ValueError("implicit_graph")
        if self.iri(token).startswith(self.protected_prefixes):
            raise ValueError("protected_graph")

    def group(self) -> None:
        """Read a balanced template or WHERE group and inspect graph clauses."""
        self.require("{")
        stack = ["}"]
        while stack:
            token = self.take()
            if token in {"{", "(", "["}:
                stack.append({"{": "}", "(": ")", "[": "]"}[token])
            elif token in {"}", ")", "]"}:
                if token != stack.pop():
                    raise ValueError("unparsable_update")
            elif token.upper() in {"GRAPH", "WITH", "INTO", "USING"}:
                if token.upper() == "USING":
                    self.accept("NAMED")
                self.target(self.take())
            elif (token.startswith("<") and token.endswith(">")) or (
                ":" in token and not token.startswith(("'", '"', "_:"))
            ):
                self.iri(token)

    def prologue(self) -> None:
        """Resolve declarations in order before the next operation."""
        while self.index < len(self.tokens):
            if self.accept("BASE"):
                self.base = self.iri(self.take())
            elif self.accept("PREFIX"):
                name = self.take()
                if not name.endswith(":"):
                    raise ValueError("unparsable_update")
                self.prefixes[name[:-1]] = self.iri(self.take())
            else:
                break

    def operation(self) -> None:
        """Recognise SPARQL Update forms, including graph management."""
        self.prologue()
        with_graph = self.accept("WITH")
        if with_graph:
            self.target(self.take())
        command = self.take().upper()
        if command in {"LOAD", "CLEAR", "DROP", "CREATE", "ADD", "MOVE", "COPY"}:
            if with_graph:
                raise ValueError("unparsable_update")
            self.accept("SILENT")
            self.accept("GRAPH")
            self.target(self.take())
            if command in {"ADD", "MOVE", "COPY"}:
                self.require("TO")
                self.accept("GRAPH")
                self.target(self.take())
            elif command == "LOAD":
                self.require("INTO")
                self.require("GRAPH")
                self.target(self.take())
            return
        if command not in {"INSERT", "DELETE"}:
            raise ValueError("unparsable_update")
        if not with_graph and (
            self.accept("DATA") or (command == "DELETE" and self.accept("WHERE"))
        ):
            self.group()
            return
        self.group()
        if command == "DELETE" and self.accept("INSERT"):
            self.group()
        while self.accept("USING"):
            self.accept("NAMED")
            self.target(self.take())
        self.require("WHERE")
        self.group()

    def check(self) -> None:
        """Check every operation in a nonempty update request."""
        self.operation()
        while self.accept(";"):
            if self.index == len(self.tokens):
                return
            self.operation()
        if self.index != len(self.tokens):
            raise ValueError("unparsable_update")


def write_decision(
    method: str,
    query_string: str,
    content_type: str,
    body: bytes,
    protected_prefixes: tuple[str, ...],
) -> str | None:
    """Allow app mutations only when their graph scope can be established."""
    media = content_type.split(";", 1)[0].strip().lower()
    try:
        fields = request_fields(query_string, media, body)
        if media == "application/sparql-update" or "update" in fields:
            if method not in {"POST", "GET"} or {"graph", "default", "query"} & fields.keys():
                raise ValueError("unparsable_update")
            if media == "application/sparql-update":
                if "update" in fields:
                    raise ValueError("unparsable_update")
                update = body.decode("utf-8")
            else:
                if len(fields["update"]) != 1 or "query" in fields:
                    raise ValueError("unparsable_update")
                update = fields["update"][0]
            UpdatePolicy(update, protected_prefixes).check()
        elif method in {"PUT", "DELETE"} or (method == "POST" and media in RDF_MEDIA):
            graphs = fields.get("graph", [])
            if "default" in fields or len(graphs) != 1 or not graphs[0]:
                return "explicit_graph_required"
            if not urlsplit(graphs[0]).scheme:
                return "unparsable_update"
            if graphs[0].startswith(protected_prefixes):
                return "protected_graph"
        else:
            return "unparsable_update"
    except (ValueError, UnicodeError) as error:
        return (
            str(error)
            if str(error) in {"variable_graph", "implicit_graph", "protected_graph"}
            else "unparsable_update"
        )
    return None


def build(directory: Path, source: Path) -> None:
    """Build a complete replacement index in a separate directory."""
    directory.mkdir(exist_ok=True)
    subprocess.run(
        [
            "qlever-index",
            "-i",
            str(directory / "rs"),
            "-f",
            str(source),
            "-F",
            "nq",
            "-m",
            "256M",
            "-j",
            "2",
            "-W",
            "--add-has-word-triples",
        ],
        check=True,
    )


def start() -> None:
    """Start this container's QLever child and wait for readiness."""
    global CHILD
    CHILD = subprocess.Popen(
        [
            "qlever-server",
            "-i",
            str(CURRENT / "rs"),
            "-p",
            "7002",
            "-t",
            "--access-token",
            TOKEN,
            "--persist-updates",
            "-m",
            "1G",
            "--service-allowed-iri-prefixes",
            "http://qlever-token-proxy:8080/",
        ]
    )
    for _ in range(120):
        try:
            with urllib.request.urlopen(BACKEND + "/?cmd=stats", timeout=1):
                return
        except OSError:
            if CHILD.poll() is not None:
                raise RuntimeError("QLever stopped during startup") from None
            time.sleep(0.25)
    raise TimeoutError("QLever startup")


def stop() -> None:
    """Stop only the child owned by this process."""
    if CHILD is not None and CHILD.poll() is None:
        CHILD.terminate()
        CHILD.wait(timeout=30)


def term(binding: dict[str, str]) -> str:
    """Serialize one SPARQL result binding as an RDF term."""
    value = binding["value"]
    if binding["type"] == "uri":
        return "<" + value + ">"
    if binding["type"] == "bnode":
        return "_:" + value
    result = json.dumps(value, ensure_ascii=False)
    if "xml:lang" in binding:
        return result + "@" + binding["xml:lang"]
    if "datatype" in binding:
        return result + "^^<" + binding["datatype"] + ">"
    return result


def rebuild() -> None:
    """Replace the index while retaining the previous index on failure."""
    source = ROOT / "snapshot.nq"
    request = urllib.request.Request(
        BACKEND,
        data=b"SELECT ?s ?p ?o ?g WHERE { GRAPH ?g { ?s ?p ?o } }",
        headers={
            "Content-Type": "application/sparql-query",
            "Accept": "application/sparql-results+json",
        },
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        rows = json.load(response)["results"]["bindings"]
    with source.open("w", encoding="utf-8") as output:
        for row in rows:
            output.write(" ".join(term(row[key]) for key in ("s", "p", "o", "g")) + " .\n")
    fresh, old = ROOT / "building", ROOT / "previous"
    if fresh.exists():
        shutil.rmtree(fresh)
    # Requests hold LOCK, so no acknowledged write can be lost during this window.
    stop()
    try:
        build(fresh, source)
        CURRENT.rename(old)
        fresh.rename(CURRENT)
        start()
    except Exception:
        if old.exists():
            shutil.rmtree(CURRENT, ignore_errors=True)
            old.rename(CURRENT)
        start()
        raise
    shutil.rmtree(old)
    source.unlink()
    print(json.dumps({"text_rebuild_quads": len(rows)}), flush=True)


def worker() -> None:
    """Rebuild after writes settle and retry failed rebuilds."""
    global DIRTY
    while True:
        time.sleep(1)
        with LOCK:
            if DIRTY and time.monotonic() - DIRTY >= 5:
                try:
                    rebuild()
                    DIRTY = 0
                except Exception as error:
                    print(f"Text rebuild failed; retrying: {error}", flush=True)
                    DIRTY = time.monotonic()


class Handler(BaseHTTPRequestHandler):
    def forward(self) -> None:
        """Authorize each mutation before forwarding under the shared write lock."""
        global DIRTY
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        query_string = urlsplit(self.path).query
        content_type = self.headers.get("Content-Type", "")
        mutation = is_mutation(self.command, query_string, content_type, body)
        caller = caller_class(self.headers.get("Authorization"))
        reason = None
        if mutation and caller == "reader":
            reason = "authentication_required"
        elif mutation and caller == "app":
            reason = write_decision(
                self.command, query_string, content_type, body, PROTECTED_PREFIXES
            )
        if reason:
            content = json.dumps({"error": "protected_graph", "reason": reason}).encode("utf-8")
            self.send_response(401 if caller == "reader" else 403)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        headers = {
            key: value
            for key, value in self.headers.items()
            if key.lower() not in {"host", "connection", "content-length", "authorization"}
        }
        headers["Authorization"] = "Bearer " + TOKEN
        request = urllib.request.Request(
            BACKEND + self.path, data=body or None, headers=headers, method=self.command
        )
        with LOCK:
            try:
                response = urllib.request.urlopen(request, timeout=300)
            except urllib.error.HTTPError as error:
                response = error
            except OSError:
                self.send_error(503)
                return
            with response:
                content = response.read()
                if mutation and response.code < 300:
                    DIRTY = time.monotonic()
                self.send_response(response.code)
                for key, value in response.headers.items():
                    if key.lower() not in {"transfer-encoding", "connection", "content-length"}:
                        self.send_header(key, value)
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

    do_GET = forward
    do_POST = forward
    do_PUT = forward
    do_DELETE = forward

    def log_message(self, *_args: object) -> None:
        pass


def terminate(*_args: object) -> None:
    """Stop the child when the container receives its termination signal."""
    stop()
    os._exit(0)


if __name__ == "__main__":
    os.chdir(ROOT)
    # Recover a crash between the two directory renames.
    if not CURRENT.exists() and (ROOT / "previous").exists():
        (ROOT / "previous").rename(CURRENT)
    if not CURRENT.exists():
        seed = ROOT / "seed.nq"
        seed.write_text('<urn:dmw-rs:bootstrap> <urn:fixture> "fictional" <urn:seed> .\n')
        build(CURRENT, seed)
    start()
    if (ROOT / "previous").exists():
        shutil.rmtree(ROOT / "previous")
    DIRTY = time.monotonic()  # Also refresh any persisted update delta after a restart.
    signal.signal(signal.SIGTERM, terminate)
    threading.Thread(target=worker, daemon=True).start()
    try:
        ThreadingHTTPServer(("0.0.0.0", 7001), Handler).serve_forever()
    finally:
        stop()
