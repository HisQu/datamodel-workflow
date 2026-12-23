"""A stand-in for `nrese-server` in the child-process tests: what DMW reads of NRESE's start and
nothing more. It binds what `NRESE_BIND_ADDR` names (port 0: the system picks), logs its start
line on standard output as NRESE does, and answers `/readyz`, `/version` (the admin token
required; its `build_revision` is `FAKE_BUILD_REVISION`, as its binary sets it, else null),
`/pid`, `/env` (the names of its environment) and `/flood` (128 KiB of log lines on standard
output, more than a pipe holds). It writes its PID to `pid` in `NRESE_DATA_DIR`, so a test can
find it after a start DMW refused. It ignores its standard input, as NRESE does.
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import override

FLOOD_BYTES = 128 * 1024


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/flood":
            line = b"INFO a fictional request was answered " + b"x" * 60 + b"\n"
            for _ in range(FLOOD_BYTES // len(line) + 1):
                sys.stdout.buffer.write(line)
            sys.stdout.flush()
        expected = f"Bearer {os.environ.get('NRESE_AUTH_ADMIN_TOKEN', '')}"
        if self.path == "/version" and self.headers.get("Authorization") != expected:
            self._answer(401, {"detail": "a fictional refusal"})
            return
        bodies = {
            "/readyz": {"status": "ready"},
            "/version": {
                "service": "nrese-server",
                "version": "fake",
                "build_revision": os.environ.get("FAKE_BUILD_REVISION") or None,
            },
            "/pid": {"pid": os.getpid()},
            "/env": {"names": sorted(os.environ)},
            "/flood": {"flooded": FLOOD_BYTES},
        }
        self._answer(200, bodies.get(self.path, {}))

    def _answer(self, status: int, body: object) -> None:
        # It runs in NRESE's environment, without DMW on its path: the standard library only.
        data = json.dumps(body).encode()  # noqa: TID251
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    @override
    def log_message(self, *_: object) -> None:  # requests are not logged
        return


def main() -> None:
    Path(os.environ["NRESE_DATA_DIR"], "pid").write_text(str(os.getpid()))
    host, port = os.environ["NRESE_BIND_ADDR"].rsplit(":", 1)
    server = ThreadingHTTPServer((host, int(port)), _Handler)
    bound_host, bound_port = server.server_address[:2]
    bound = f"{bound_host!s}:{bound_port}"
    sys.stdout.write(f"INFO nrese-server bootstrap complete bind_address={bound}\n")
    sys.stdout.flush()
    server.serve_forever()


if __name__ == "__main__":
    main()
