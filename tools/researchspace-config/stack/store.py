"""Local QLever gateway. Serialize writes with a complete RDF+text rebuild.

No Docker socket, external URLs or DMW credentials. Only this container's child
process is stopped. Every named graph, including ResearchSpace configuration,
is copied. A failed build leaves the old index and its persisted delta intact.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path("/data")
CURRENT = ROOT / "current"
LOCK = threading.RLock()
DIRTY = 0.0
BACKEND = "http://127.0.0.1:7002"
TOKEN = "fictional-rs-trial-token"
CHILD: subprocess.Popen[bytes] | None = None


def build(directory: Path, source: Path) -> None:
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
    if CHILD is not None and CHILD.poll() is None:
        CHILD.terminate()
        CHILD.wait(timeout=30)


def term(binding: dict[str, str]) -> str:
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
        global DIRTY
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        headers = {
            key: value
            for key, value in self.headers.items()
            if key.lower() not in {"host", "connection", "content-length"}
        }
        request = urllib.request.Request(
            BACKEND + self.path, data=body or None, headers=headers, method=self.command
        )
        media = self.headers.get("Content-Type", "").split(";", 1)[0]
        form = (
            parse_qs(body.decode("utf-8", errors="replace"))
            if media == "application/x-www-form-urlencoded"
            else {}
        )
        mutation = (
            self.command in {"PUT", "DELETE", "PATCH"}
            or "update" in form
            or media == "application/sparql-update"
            or (
                self.command == "POST"
                and media
                in {
                    "text/turtle",
                    "application/n-triples",
                    "application/n-quads",
                    "application/trig",
                    "application/rdf+xml",
                }
            )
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
    signal.signal(signal.SIGTERM, lambda *_: (stop(), os._exit(0)))
    threading.Thread(target=worker, daemon=True).start()
    try:
        ThreadingHTTPServer(("0.0.0.0", 7001), Handler).serve_forever()
    finally:
        stop()
