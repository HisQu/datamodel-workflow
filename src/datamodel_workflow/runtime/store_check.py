"""HTTP client for the backend-agnostic store-check protocol (`dmw-store-check/1`).

Any store that implements the protocol can run DMW's isolated draft checks; NRESE does
at `/api/v1/draft-check`. This adapter only moves requests and replies: the validation
layer pins the capabilities, builds each request and checks every reply
(`validation.store_execution`). Transport failures surface as the exceptions that layer
already classifies: `TimeoutError` as a timeout, `OSError` as an unavailable store and
`ValueError` (or a reply that doesn't validate) as an invalid reply.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

import requests
from pydantic import BaseModel, ConfigDict

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.validation.rdf import load_graphs
from datamodel_workflow.validation.store_execution import (
    StoreCapabilities,
    StoreReply,
    StoreRequest,
    StoreSelection,
)

PROTOCOL = "dmw-store-check/1"
CAPABILITIES_PATH = "/api/v1/draft-check/capabilities"
CHECK_PATH = "/api/v1/draft-check"
# Time on top of a check's own limit for the request and reply to travel.
TRANSPORT_MARGIN_SECONDS = 10.0


class DeclaredCapabilities(BaseModel):
    """A store's capability declaration as the protocol states it."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    protocol: str
    operations: tuple[str, ...]
    profiles: tuple[str, ...]
    semantics: tuple[str, ...]
    build_id: str
    max_seconds: float

    def capabilities(self) -> StoreCapabilities:
        return StoreCapabilities.model_validate(
            {
                "operations": frozenset(self.operations),
                "profiles": frozenset(self.profiles),
                "semantics": frozenset(self.semantics),
                "build_id": self.build_id,
            }
        )


def _headers(token: str | None) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _send(
    session: Any, method: str, url: str, *, timeout: float, **kwargs: Any
) -> requests.Response:
    try:
        response: requests.Response = session.request(
            method, url, timeout=timeout, **kwargs
        )
    except requests.Timeout as error:
        raise TimeoutError("store check timed out in transport") from error
    except requests.RequestException as error:
        raise OSError(f"store unavailable: {type(error).__name__}") from error
    if response.status_code >= 500:
        raise OSError(f"store unavailable: HTTP {response.status_code}")
    if response.status_code != 200:
        raise ValueError(f"store refused the request: HTTP {response.status_code}")
    return response


def fetch_capabilities(
    base_url: str,
    *,
    token: str | None = None,
    session: Any = None,
    timeout: float = 15.0,
) -> DeclaredCapabilities:
    """The store's declaration; a store of another protocol is refused."""
    response = _send(
        session or requests.Session(),
        "GET",
        base_url.rstrip("/") + CAPABILITIES_PATH,
        timeout=timeout,
        headers=_headers(token),
    )
    declared = DeclaredCapabilities.model_validate_json(response.text)
    if declared.protocol != PROTOCOL:
        raise ValueError(f"store speaks {declared.protocol!r}, not {PROTOCOL!r}")
    return declared


def _ntriples(graph: Any) -> str:
    text = graph.serialize(format="nt")
    return text.decode("utf-8") if isinstance(text, bytes) else str(text)


def request_body(request: StoreRequest) -> dict[str, object]:
    """The protocol's JSON for one check.

    SHACL and query checks carry exactly the inputs the validator pinned. Reasoning
    checks carry the whole ontology and data, as the validator loads them.
    """
    active = request.active
    inputs: dict[str, str] = {}
    if request.operation == "reasoning":
        tbox, abox, _shapes = load_graphs(request.inputs)
        inputs = {"data": _ntriples(abox), "schema": _ntriples(tbox)}
    else:
        for key, text in (
            ("data", active.data),
            ("schema", active.schema),
            ("shapes", active.shapes),
            ("query", active.query.text if active.query else None),
        ):
            if text is not None:
                inputs[key] = text
    return {
        "protocol": PROTOCOL,
        "operation": request.operation,
        "request_sha256": request.request_sha256,
        "scope": request.scope.model_dump(mode="json"),
        "build_id": request.build_id,
        "semantics_id": request.semantics_id,
        "profile": request.profile,
        "input_hashes": dict(request.input_hashes),
        "limits": asdict(request.limits),
        "inputs": inputs,
    }


class HttpStoreExecutor:
    """Runs one draft check per call against a store's protocol endpoint."""

    def __init__(
        self, base_url: str, *, token: str | None = None, session: Any = None
    ) -> None:
        self.url = base_url.rstrip("/") + CHECK_PATH
        self.token = token
        self.session = session or requests.Session()

    def __call__(self, request: StoreRequest) -> StoreReply:
        response = _send(
            self.session,
            "POST",
            self.url,
            timeout=request.limits.max_seconds + TRANSPORT_MARGIN_SECONDS,
            json=request_body(request),
            headers=_headers(self.token),
        )
        return StoreReply.model_validate_json(response.text)


def store_selection(
    base_url: str,
    scope: ThreadScope,
    *,
    profile: str,
    semantics_id: str | None = None,
    require_reasoning: bool = False,
    token: str | None = None,
    session: Any = None,
) -> StoreSelection:
    """A selection pinned to the store's current declaration.

    Without an explicit semantics, the store's only declared semantics is used; a
    store declaring several needs the caller to choose.
    """
    declared = fetch_capabilities(base_url, token=token, session=session)
    if semantics_id is None:
        if len(declared.semantics) != 1:
            raise ValueError("the store declares several semantics; choose one")
        semantics_id = declared.semantics[0]
    return StoreSelection(
        capabilities=declared.capabilities(),
        scope=scope,
        profile=profile,
        semantics_id=semantics_id,
        execute=HttpStoreExecutor(base_url, token=token, session=session),
        require_reasoning=require_reasoning,
    )
