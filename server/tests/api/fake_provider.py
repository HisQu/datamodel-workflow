"""A loopback OpenAI-compatible provider for server-key tests. Every answer is fictional.

`GET /v1/models` lists `fictional-model` and `fictional-leaky`. On chat completions,
`fictional-model` calls the first tool it is offered, then answers once the last message
is a tool result. `fictional-leaky` fails with 400 and echoes the request's
`Authorization` header and the key in its error body, as a careless provider might. The
provider records each request's `Authorization` header.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Final, override

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from pydantic import JsonValue

MODELS: Final = ("fictional-model", "fictional-leaky")
ANSWER: Final = "A fictional answer from the server key."


def _chunk(model: str, delta: dict[str, JsonValue], finish: str | None = None) -> str:
    return compact_json_text(
        {
            "id": "chunk",
            "object": "chat.completion.chunk",
            "created": 0,
            "model": model,
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
        }
    )


def _usage(model: str) -> str:
    return compact_json_text(
        {
            "id": "chunk",
            "object": "chat.completion.chunk",
            "created": 0,
            "model": model,
            "choices": [],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18},
        }
    )


class FakeProvider:
    def __init__(self) -> None:
        self.authorizations: list[str] = []
        provider = self

        class Handler(BaseHTTPRequestHandler):
            @override
            def log_message(self, format: str, *args: object) -> None:
                del format, args

            def _json(self, status: int, body: dict[str, JsonValue]) -> None:
                data = compact_json_text(body).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _event(self, text: str) -> None:
                self.wfile.write(f"data: {text}\n\n".encode())
                self.wfile.flush()

            def do_GET(self) -> None:
                provider.authorizations.append(self.headers.get("authorization", ""))
                self._json(
                    200,
                    {
                        "object": "list",
                        "data": [
                            {"id": model, "object": "model", "created": 0, "owned_by": "fixture"}
                            for model in MODELS
                        ],
                    },
                )

            def do_POST(self) -> None:
                request = json.loads(self.rfile.read(int(self.headers.get("content-length", "0"))))
                authorization = self.headers.get("authorization", "")
                provider.authorizations.append(authorization)
                model = str(request["model"])
                if model == "fictional-leaky":
                    self._json(
                        400,
                        {"error": {"message": f"Bad request with {authorization}", "type": "x"}},
                    )
                    return
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                last = request["messages"][-1]
                tools = request.get("tools") or []
                if tools and last.get("role") != "tool":
                    call: dict[str, JsonValue] = {
                        "index": 0,
                        "id": "call_fictional",
                        "type": "function",
                        "function": {"name": tools[0]["function"]["name"], "arguments": "{}"},
                    }
                    self._event(_chunk(model, {"role": "assistant", "tool_calls": [call]}))
                    self._event(_chunk(model, {}, "tool_calls"))
                else:
                    self._event(_chunk(model, {"role": "assistant", "content": ANSWER}))
                    self._event(_chunk(model, {}, "stop"))
                self._event(_usage(model))
                self._event("[DONE]")

        self._http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._http.daemon_threads = True
        self._thread = threading.Thread(target=self._http.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._http.server_address[1]}/v1"

    def __enter__(self) -> FakeProvider:
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._http.shutdown()
        self._http.server_close()
