"""GitHub ref and pinned-content verification without network access."""

from __future__ import annotations

import base64
from collections.abc import Mapping
from typing import Any

import requests

from datamodel_workflow.datamodel_snapshots.models import git_blob_sha

REPO = "HisQu/Repo"
A = "a" * 40
B = "b" * 40
BODY = b"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"


class Response:
    def __init__(
        self, status: int, payload: Any | None = None, etag: str | None = None
    ) -> None:
        self.status_code = status
        self.payload = payload if payload is not None else {}
        self.headers = {"ETag": etag} if etag else {}

    def json(self) -> Any:
        return self.payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def ref(sha: str, etag: str = '"v1"') -> Response:
    return Response(200, {"object": {"sha": sha, "type": "commit"}}, etag)


def file(content: bytes = BODY, *, sha: str | None = None) -> Response:
    return Response(
        200,
        {
            "type": "file",
            "encoding": "base64",
            "content": base64.b64encode(content).decode() + "\n",
            "sha": sha or git_blob_sha(content),
        },
    )


class FakeGet:
    def __init__(self) -> None:
        self.answers: list[Response | Exception] = []
        self.calls: list[tuple[str, dict[str, str]]] = []

    def __call__(self, url: str, headers: Mapping[str, str]) -> Response:
        self.calls.append((url, dict(headers)))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
