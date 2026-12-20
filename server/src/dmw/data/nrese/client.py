"""NRESE's published contracts as DMW calls them (ADR-0049 point 1): the repository API
(`/api/v1/repositories/{id}` and its `query`), RDF4J's `statements` and `size` on the same
repositories, the SPARQL Protocol's dataset parameters, `/readyz` and `/version`. OWL-RS
`docs/ops/http-api.md` at the pinned commit is the contract;
`tests/data/nrese/test_nrese_contracts.py` holds DMW to it.

Every call waits at most the caller's seconds for each read of the answer (urllib's socket
timeout); a repository's query timeout stops a query on NRESE's side too (G-5), a write stops at
the server's update timeout. A refusal comes back as `NreseRefusal` with the
problem document's type and detail; no answer at all as `NreseUnreachable`. The bearer token
goes only into the request header, never into an error or a log line.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final
from urllib.parse import quote, urlencode

from pydantic import BaseModel, ConfigDict, ValidationError

from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.provider_http import NoAnswer, OutwardRequest, ProviderHttp

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import SecretStr

PROVIDER: Final = "NRESE"
N_TRIPLES: Final = "application/n-triples"
N_QUADS: Final = "application/n-quads"
SPARQL_RESULTS_JSON: Final = "application/sparql-results+json"
_PROBLEM_TYPES: Final = "https://nrese.dev/problems/"
_LONGEST_QUERY_TIMEOUT_MS: Final = 3_600_000
"""NRESE takes a repository's query timeout from 1 ms to 1 h."""


class NreseReasoning(StrEnum):
    """A repository's reasoning, by NRESE's mode name."""

    OWL_2_RL = "owl2-rl"
    OWL_2_DL = "owl2-dl"
    DISABLED = "disabled"


class NreseRefusal(Exception):  # noqa: N818 - NRESE's answer, not DMW's error
    """NRESE answered with a refusal. `problem` is the problem type's last segment
    (`bad-request`, `reasoner-reject`, ...); `rule` the violated constraint of a
    `reasoner-reject`."""

    def __init__(self, status: int, problem: str, detail: str, rule: str | None) -> None:
        super().__init__(f"NRESE answered {status} ({problem}): {detail}")
        self.status = status
        self.problem = problem
        self.detail = detail
        self.rule = rule


class NreseUnreachable(Exception):  # noqa: N818 - no answer, not DMW's error
    """No usable answer: none in time (`timed_out`), or the connection or the body failed."""

    def __init__(self, failure: NoAnswer) -> None:
        super().__init__(f"NRESE gave no usable answer ({failure.error}).")
        self.timed_out = failure.timed_out


class _ReasonerReject(BaseModel):
    model_config = ConfigDict(extra="ignore")
    violated_constraint: str | None = None


class _Problem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    type: str = "about:blank"
    detail: str = ""
    reasoner_reject: _ReasonerReject | None = None


class NreseBuild(BaseModel):
    """What `/version` says of the build, as far as DMW reads it."""

    model_config = ConfigDict(extra="ignore")
    service: str
    version: str


class _DraftCapabilities(BaseModel):
    model_config = ConfigDict(extra="ignore")
    build_id: str


class NreseOutsideProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")
    what: list[str]


class NreseClassification(BaseModel):
    """A classification's JSON answer, as far as DMW reads it (`http-api.md`, Classification)."""

    model_config = ConfigDict(extra="ignore")
    engine: str
    complete: bool
    incomplete: list[str]
    consistent: bool | None
    unsatisfiable: list[str]
    outside_profile: NreseOutsideProfile | None = None


@dataclass(frozen=True, slots=True)
class DatasetScope:
    """A query's dataset (SPARQL Protocol `default-graph-uri`, `named-graph-uri`) and whether
    it reads the inferred statements (`infer`)."""

    infer: bool
    default_graphs: Sequence[str] = ()
    named_graphs: Sequence[str] = ()


@final
class NreseClient:
    """One NRESE server, by its root URL (`http://127.0.0.1:<port>`). Calls block the calling
    thread; the check engine calls on its run thread."""

    __slots__ = ("_headers", "_response_limit_bytes", "_root")

    def __init__(self, root: str, *, token: SecretStr | None, response_limit_bytes: int) -> None:
        self._root = root.rstrip("/")
        self._headers = (
            {} if token is None else {"Authorization": f"Bearer {token.get_secret_value()}"}
        )
        self._response_limit_bytes = response_limit_bytes

    @property
    def root(self) -> str:
        return self._root

    def ready(self, seconds: float) -> bool:
        """`/readyz` answers `ready`."""
        try:
            self._send("GET", "/readyz", seconds)
        except (NreseRefusal, NreseUnreachable):
            return False
        return True

    def build(self, seconds: float) -> NreseBuild:
        body = self._send("GET", "/version", seconds, accept="application/json")
        try:
            return NreseBuild.model_validate_json(body)
        except ValidationError:
            raise NreseRefusal(
                200, "unexpected-answer", "/version did not answer as documented.", None
            ) from None

    def build_id(self, seconds: float) -> str:
        """The build as `/api/v1/draft-check/capabilities` names it: `nrese-server <version>
        <semantics>`, then the source revision where the build was given one."""
        body = self._send(
            "GET", "/api/v1/draft-check/capabilities", seconds, accept="application/json"
        )
        try:
            return _DraftCapabilities.model_validate_json(body).build_id
        except ValidationError:
            raise NreseRefusal(
                200, "unexpected-answer", "The capabilities did not answer as documented.", None
            ) from None

    def create_repository(
        self, repository: str, reasoning: NreseReasoning, *, query_timeout_ms: int, seconds: float
    ) -> None:
        settings = {
            "title": repository,
            "reasoning": reasoning.value,
            "query_timeout_ms": max(1, min(query_timeout_ms, _LONGEST_QUERY_TIMEOUT_MS)),
        }
        self._send(
            "PUT",
            _repository(repository),
            seconds,
            body=compact_json_text(settings).encode(),
            content_type="application/json",
        )

    def delete_repository(self, repository: str, seconds: float) -> None:
        """Gone, also when it was never made."""
        try:
            self._send("DELETE", _repository(repository), seconds)
        except NreseRefusal as refusal:
            if refusal.status != 404:  # not found: already gone
                raise

    def send_statements(
        self,
        repository: str,
        n_quads: bytes,
        *,
        replace: bool,
        seconds: float,
        preserve_labels: bool = False,
    ) -> None:
        """Adds the N-Quads, each to the graph it names (the default graph for none); with
        `replace`, they become all the repository holds. A payload's blank nodes are fresh;
        `preserve_labels` asks NRESE to keep them (RDF4J `preserveNodeId`); the pinned build
        reads it only for a transaction's removals, and the fix is announced for v1.5.2. A
        kept label names whatever node of that label the repository holds, so send only labels
        read from its answers or unique to the run."""
        query = "?preserveNodeId=true" if preserve_labels else ""
        self._send(
            "PUT" if replace else "POST",
            f"/repositories/{quote(repository, safe='')}/statements{query}",
            seconds,
            body=n_quads,
            content_type=N_QUADS,
        )

    def remove_graph(self, repository: str, graph: str, seconds: float) -> None:
        """Every statement of `graph` removed."""
        query = urlencode([("context", f"<{graph}>")])
        self._send(
            "DELETE", f"/repositories/{quote(repository, safe='')}/statements?{query}", seconds
        )

    def size(self, repository: str, graph: str, seconds: float) -> int:
        """How many statements `graph` holds."""
        query = urlencode([("context", f"<{graph}>")])
        body = self._send(
            "GET", f"/repositories/{quote(repository, safe='')}/size?{query}", seconds
        )
        try:
            return int(body.decode("ascii").strip())
        except (UnicodeDecodeError, ValueError):
            raise NreseRefusal(
                200, "unexpected-answer", "/size did not answer a number.", None
            ) from None

    def classification(self, repository: str, seconds: float) -> NreseClassification:
        """The OWL 2 DL classification of everything the repository asserts; a request that
        ends early stops it on the server."""
        body = self._send(
            "GET", f"{_repository(repository)}/classification", seconds, accept="application/json"
        )
        try:
            return NreseClassification.model_validate_json(body)
        except ValidationError:
            raise NreseRefusal(
                200, "unexpected-answer", "/classification did not answer as documented.", None
            ) from None

    def query(
        self, repository: str, query: str, scope: DatasetScope, *, accept: str, seconds: float
    ) -> bytes:
        form = [
            ("query", query),
            ("infer", "true" if scope.infer else "false"),
            *(("default-graph-uri", graph) for graph in scope.default_graphs),
            *(("named-graph-uri", graph) for graph in scope.named_graphs),
        ]
        return self._send(
            "POST",
            f"{_repository(repository)}/query",
            seconds,
            body=urlencode(form).encode(),
            content_type="application/x-www-form-urlencoded",
            accept=accept,
        )

    def _send(  # noqa: PLR0913 - one HTTP request's parts
        self,
        method: str,
        path: str,
        seconds: float,
        *,
        body: bytes | None = None,
        content_type: str | None = None,
        accept: str | None = None,
    ) -> bytes:
        headers = dict(self._headers)
        if content_type is not None:
            headers["Content-Type"] = content_type
        if accept is not None:
            headers["Accept"] = accept
        http = ProviderHttp(
            provider=PROVIDER,
            timeout_seconds=max(seconds, 0.001),
            response_limit_bytes=self._response_limit_bytes,
            direct=True,
        )
        outcome = http.exchange_blocking(OutwardRequest(method, self._root + path, headers, body))
        if isinstance(outcome, NoAnswer):
            raise NreseUnreachable(outcome)
        if outcome.body_failure is not None:
            raise NreseUnreachable(outcome.body_failure)
        if not outcome.succeeded:
            raise _refusal(outcome.status, outcome.body)
        return outcome.body


def _repository(repository: str) -> str:
    return f"/api/v1/repositories/{quote(repository, safe='')}"


def _refusal(status: int, body: bytes) -> NreseRefusal:
    """The refusal by its problem document; a plain-text one (a SPARQL parse error under the
    `plain-text` profile) keeps its text as the detail."""
    try:
        problem = _Problem.model_validate_json(body)
    except ValidationError:
        return NreseRefusal(status, "plain-text", body.decode("utf-8", errors="replace"), None)
    name = problem.type.removeprefix(_PROBLEM_TYPES)
    rule = None if problem.reasoner_reject is None else problem.reasoner_reject.violated_constraint
    return NreseRefusal(status, name, problem.detail, rule)
