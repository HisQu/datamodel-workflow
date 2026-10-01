"""Graph Store replacement and bounded SPARQL reads for immutable export graphs.

This adapter supplies no live-dataset compare-and-swap capability. Its configured
endpoint and optional authorization headers are server-owned, never request data.
PUT retries replace the same exact graph, retaining graph-scoped blank nodes.
"""

from datamodel_workflow.core.execution import BoundedExecutor

import asyncio
import time
from collections.abc import Mapping
from typing import Literal, cast

import requests
from pydantic import BaseModel, ConfigDict, Field

from datamodel_workflow.core.errors import InvalidRequest

from datamodel_workflow.core.content_hash import json_sha256
from ..http_response import read_http_response
from ..validation.cq import compare_answer, readonly_query_details
from ..validation.models import (
    CQResult,
    CompetencyQuestion,
    RdfTerm,
    SectionResult,
    ValidationPolicy,
)
from .models import ExportGraph
from .config import GraphStoreConfig as GraphStoreConfig


class _Binding(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", populate_by_name=True)
    type: Literal["uri", "bnode", "literal", "typed-literal"]
    value: str
    datatype: str | None = None
    language: str | None = Field(default=None, alias="xml:lang")

    def term(self) -> RdfTerm:
        kind: Literal["uri", "bnode", "literal"] = (
            "literal" if self.type == "typed-literal" else self.type
        )
        return RdfTerm(kind, self.value, self.datatype, self.language)


class _Rows(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore")
    bindings: list[dict[str, _Binding]]


class _Answer(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore")
    boolean: bool | None = None
    results: _Rows | None = None


class GraphStoreDestination:
    """One standard protocol sink; deployment compatibility is tested separately."""

    supports_live_promotion = False

    def __init__(
        self,
        config: GraphStoreConfig,
        *,
        headers: Mapping[str, str] | None = None,
        session: requests.Session | None = None,
        bounded_executor: BoundedExecutor,
    ) -> None:
        self.bounded_executor = bounded_executor
        self.config = config
        self.headers = dict(headers or {})
        self.session = session or requests.Session()
        self._owns_session = session is None
        # Deployment proxies/credentials must be explicit in this server-owned adapter.
        self.session.trust_env = False

    @property
    def configuration_sha256(self) -> str:
        """Pin endpoint/deployment authority while allowing credential rotation."""
        return json_sha256(
            (self.config.deployment_id, self.config.data_url, self.config.query_url)
        )

    def close(self) -> None:
        if self._owns_session:
            self.session.close()

    async def replace(self, graph: ExportGraph) -> None:
        await asyncio.to_thread(self._replace, graph)

    def _replace(self, graph: ExportGraph) -> None:
        deadline = time.monotonic() + self.config.timeout_seconds
        with self.session.put(
            self.config.data_url,
            params={"graph": graph.descriptor.graph_iri},
            data=graph.content,
            headers={**self.headers, "Content-Type": "application/n-triples"},
            timeout=self.config.timeout_seconds,
            allow_redirects=False,
            stream=True,
        ) as response:
            if 300 <= response.status_code < 400:
                raise InvalidRequest(
                    "graph store redirected a configured write endpoint",
                    code="export.graph_store.write_redirect",
                )
            response.raise_for_status()
            read_http_response(
                response.raw,
                deadline=deadline,
                max_bytes=self.config.max_response_bytes,
            )

    async def check_cq(
        self,
        cq: CompetencyQuestion,
        graph_iri: str,
        policy: ValidationPolicy,
    ) -> CQResult:
        try:
            return await asyncio.to_thread(self._check_cq, cq, graph_iri, policy)
        except (
            requests.RequestException,
            OSError,
            ValueError,
            TimeoutError,
            InvalidRequest,
        ):
            return CQResult(
                cq.cq_id,
                SectionResult("unavailable", "store CQ execution unavailable"),
                SectionResult("skipped", "store CQ did not execute"),
            )

    def _check_cq(
        self,
        cq: CompetencyQuestion,
        graph_iri: str,
        policy: ValidationPolicy,
    ) -> CQResult:
        if not cq.query:
            raise InvalidRequest(
                "store CQ requires a released read-only query",
                code="export.cq.query_required",
            )
        operation, _variables = self.bounded_executor(
            readonly_query_details,
            (cq.query,),
            seconds=policy.max_seconds,
            label="store CQ syntax",
        )
        timeout = min(policy.max_seconds, self.config.timeout_seconds)
        deadline = time.monotonic() + timeout
        with self.session.post(
            self.config.query_url,
            data={"query": cq.query, "default-graph-uri": graph_iri},
            headers={**self.headers, "Accept": "application/sparql-results+json"},
            timeout=timeout,
            stream=True,
            allow_redirects=False,
        ) as response:
            if 300 <= response.status_code < 400:
                raise InvalidRequest(
                    "graph store redirected a configured read endpoint",
                    code="export.graph_store.read_redirect",
                )
            response.raise_for_status()
            _status, _headers, content = read_http_response(
                response.raw,
                deadline=deadline,
                max_bytes=self.config.max_response_bytes,
            )
        answer = _Answer.model_validate_json(content)
        if operation == "ASK":
            if answer.boolean is None or answer.results is not None:
                raise InvalidRequest(
                    "store returned an invalid ASK result",
                    code="export.graph_store.invalid_ask_result",
                )
            ask, rows = answer.boolean, None
        else:
            if answer.results is None or answer.boolean is not None:
                raise InvalidRequest(
                    "store returned an invalid SELECT result",
                    code="export.graph_store.invalid_select_result",
                )
            if len(answer.results.bindings) > policy.max_results:
                raise InvalidRequest(
                    "store CQ exceeds the released result limit",
                    code="export.cq.result_limit",
                )
            ask = None
            rows = tuple(
                {name: binding.term() for name, binding in row.items()}
                for row in answer.results.bindings
            )
        # One comparison authority, including ordered rows and reviewed expectations.
        comparison = compare_answer(cq, ask, rows)
        return CQResult(
            cq.cq_id,
            SectionResult("passed", "store read-only CQ executed"),
            comparison,
            ask,
            rows,
        )


def cq_result_facts(result: CQResult) -> dict[str, object]:
    """Persist the same typed observed answers as the local checker."""
    from dataclasses import asdict

    return cast(dict[str, object], asdict(result))
