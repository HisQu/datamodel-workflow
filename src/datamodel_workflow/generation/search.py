"""Exact, bounded corpus-search tool replies recovered from stage transcripts."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

import json
from collections.abc import Callable, Mapping
from typing import Any, Literal, Self

from gta.completion import Message
from pydantic import Field, FiniteFloat, model_validator

from ..corpus.config import CorpusSearchPolicy
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.models import FrozenModel
from .request_tools import MAX_TOOL_REPLY_BYTES
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.generation.stages.modelling import duplicate_free_json_object


class SearchHit(FrozenModel):
    source: SourceDocument
    score: FiniteFloat


class SearchReceipt(FrozenModel):
    """One complete search reply; the stage transcript is its durable owner."""

    project_id: str = Field(min_length=1)
    corpus_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    normalized_query: str = Field(min_length=1)
    query_mode: Literal["terms_any"] = "terms_any"
    ranking: Literal["text_score_desc"] = "text_score_desc"
    limit: int = Field(ge=1, strict=True)
    visibility_version: int = Field(ge=0, strict=True)
    candidate_count: int = Field(ge=0, strict=True)
    candidate_cap: int = Field(ge=1, strict=True)
    incomplete: bool
    omission_reasons: tuple[str, ...] = ()
    hits: tuple[SearchHit, ...] = ()

    @model_validator(mode="after")
    def consistent_page(self) -> Self:
        if (
            self.candidate_count > self.candidate_cap
            or self.candidate_count < len(self.hits)
            or len(self.hits) > self.limit
            or self.incomplete != bool(self.omission_reasons)
            or len(set(self.omission_reasons)) != len(self.omission_reasons)
            or set(self.omission_reasons)
            - {
                "candidate_cap",
                "source_limit",
                "segment_limit",
                "total_limit",
                "result_limit",
                "reply_limit",
            }
            or len({hit.source.source_id for hit in self.hits}) != len(self.hits)
            or len({hit.source.document for hit in self.hits}) != len(self.hits)
            or any(
                first.score < second.score
                for first, second in zip(self.hits, self.hits[1:], strict=False)
            )
        ):
            raise ValueError("corpus search result metadata is inconsistent")
        return self


def search_arguments(
    arguments: Mapping[str, Any],
    policy: CorpusSearchPolicy,
) -> tuple[str, int]:
    """Resolve the only provider-controlled search arguments under installed bounds."""
    if not isinstance(arguments, Mapping) or set(arguments) - {"query", "limit"}:
        raise InvalidRequest(
            "unexpected corpus search argument", code="search.argument_unknown"
        )
    query = arguments.get("query")
    if not isinstance(query, str):
        raise InvalidRequest(
            "corpus search query must be text", code="search.query_invalid"
        )
    policy.search_terms(query)
    limit = arguments.get("limit", policy.default_results)
    if type(limit) is not int or not 1 <= limit <= policy.max_results:
        raise InvalidRequest(
            "corpus search limit exceeds installed policy",
            code="search.limit_out_of_range",
        )
    return query, limit


def merge_evidence_sources(
    prepared: tuple[SourceDocument, ...],
    discovered: tuple[SourceDocument, ...],
) -> tuple[SourceDocument, ...]:
    """Deduplicate exact rediscovery without changing primary-source ownership."""
    by_id: dict[str, SourceDocument] = {}
    by_document: dict[DocumentRef, SourceDocument] = {}
    result: list[SourceDocument] = []
    for source in (*prepared, *discovered):
        existing = by_id.get(source.source_id) or by_document.get(source.document)
        if existing is not None:
            if existing != source:
                raise IntegrityViolation(
                    "search source alias or exact revision conflicts"
                )
            continue
        by_id[source.source_id] = source
        by_document[source.document] = source
        result.append(source)
    return tuple(result)


class SearchSession:
    """Explicit transient evidence for one run, including restored stage replies."""

    def __init__(
        self,
        *,
        policy: CorpusSearchPolicy,
        project_id: str,
        corpus_id: str,
        prepared_sources: tuple[SourceDocument, ...] = (),
        on_discovered: Callable[[tuple[DocumentRef, ...]], None] | None = None,
    ) -> None:
        self.policy = policy
        self.project_id = project_id
        self.corpus_id = corpus_id
        self.prepared_sources = prepared_sources
        self.discovered_sources: tuple[SourceDocument, ...] = ()
        self.on_discovered = on_discovered

    @property
    def sources(self) -> tuple[SourceDocument, ...]:
        return merge_evidence_sources(self.prepared_sources, self.discovered_sources)

    def bound(self, receipt: SearchReceipt) -> SearchReceipt:
        """Keep complete ranked hits within this run's remaining evidence and reply budgets."""
        known = self.sources
        merge_evidence_sources(known, tuple(hit.source for hit in receipt.hits))
        known_documents = {source.document for source in known}
        prepared_documents = {source.document for source in self.prepared_sources}
        used = sum(
            len(source.text)
            for source in known
            if source.document not in prepared_documents
        )
        kept: list[SearchHit] = []
        total_limited = False
        for hit in receipt.hits:
            source = hit.source
            if source.document not in known_documents:
                if (
                    used + len(source.text)
                    > self.policy.max_total_discovered_characters
                ):
                    total_limited = True
                    continue
                used += len(source.text)
                known_documents.add(source.document)
            kept.append(hit)
        if total_limited:
            receipt = receipt.model_copy(
                update={
                    "hits": tuple(kept),
                    "incomplete": True,
                    "omission_reasons": tuple(
                        dict.fromkeys((*receipt.omission_reasons, "total_limit"))
                    ),
                }
            )
        return bound_search_receipt(receipt)

    def accept(self, receipt: SearchReceipt, *, query: str, limit: int) -> None:
        """Validate and expose one complete reply before its next provider use."""
        if not isinstance(receipt, SearchReceipt):
            raise IntegrityViolation("corpus search adapter returned an untyped reply")
        policy = self.policy
        if (
            receipt.project_id != self.project_id
            or receipt.corpus_id != self.corpus_id
            or receipt.query != query
            or receipt.normalized_query != policy.normalized_query(query)
            or receipt.limit != limit
            or receipt.limit > policy.max_results
            or receipt.candidate_cap != policy.candidate_cap
        ):
            raise IntegrityViolation(
                "corpus search receipt differs from frozen call, scope or policy"
            )
        if any(
            hit.source.document.project_id != self.project_id
            or hit.source.document.corpus_id != self.corpus_id
            or len(hit.source.text) > policy.max_source_characters
            or len(hit.source.segments) > policy.max_segments_per_result
            for hit in receipt.hits
        ):
            raise IntegrityViolation(
                "corpus search source exceeds frozen scope or policy"
            )
        previous = self.sources
        merged = merge_evidence_sources(
            previous, tuple(hit.source for hit in receipt.hits)
        )
        added = merged[len(previous) :]
        prepared_documents = {item.document for item in self.prepared_sources}
        total = sum(
            len(source.text)
            for source in merged
            if source.document not in prepared_documents
        )
        if total > policy.max_total_discovered_characters:
            raise IntegrityViolation(
                "corpus search exceeds total discovered text limit"
            )
        if added and self.on_discovered is not None:
            self.on_discovered(tuple(source.document for source in added))
        self.discovered_sources = merge_evidence_sources(
            self.discovered_sources,
            tuple(hit.source for hit in receipt.hits),
        )


def bound_search_receipt(receipt: SearchReceipt) -> SearchReceipt:
    """Omit whole ranked hits until the exact reply fits the shared tool bound."""
    bounded = receipt

    def reply_size(value: SearchReceipt) -> int:
        return len(
            json.dumps(
                value.model_dump(mode="json"),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )

    while reply_size(bounded) > MAX_TOOL_REPLY_BYTES:
        if not bounded.hits:
            raise IntegrityViolation(
                "corpus search metadata exceeds the tool reply bound"
            )
        reasons = tuple(dict.fromkeys((*bounded.omission_reasons, "reply_limit")))
        bounded = bounded.model_copy(
            update={
                "hits": bounded.hits[:-1],
                "incomplete": True,
                "omission_reasons": reasons,
            }
        )
    return bounded


def parse_corpus_search_transcript(
    transcript: tuple[Message, ...],
    *,
    session: SearchSession | None,
    allow_search: bool = True,
) -> tuple[SearchReceipt, ...]:
    """Match exact search calls/replies and rebuild their checked evidence in order."""
    pending: dict[str, Mapping[str, Any]] = {}
    seen: set[str] = set()
    receipts: list[SearchReceipt] = []
    for message in transcript:
        if message.role == "assistant":
            for call in message.tool_calls:
                if call.name != "corpus_search":
                    continue
                if session is None or not allow_search or call.id in seen:
                    raise IntegrityViolation(
                        "unexpected or repeated corpus search call"
                    )
                seen.add(call.id)
                pending[call.id] = call.arguments
        elif message.role == "tool" and message.tool_call_id in pending:
            assert message.tool_call_id is not None
            arguments = pending.pop(message.tool_call_id)
            if (
                message.content is None
                or len(message.content.encode("utf-8")) > MAX_TOOL_REPLY_BYTES
            ):
                raise IntegrityViolation("corpus search reply is missing or oversized")
            value = json.loads(
                message.content, object_pairs_hook=duplicate_free_json_object
            )
            if not isinstance(value, dict):
                raise IntegrityViolation("corpus search reply must be an object")
            if value.get("error") in {"invalid_tool_input", "tool_limit_reached"}:
                if set(value) != {"error", "message"} or not isinstance(
                    value["message"], str
                ):
                    raise IntegrityViolation("invalid corpus search tool error")
                continue
            assert session is not None
            query, limit = search_arguments(arguments, session.policy)
            receipt = SearchReceipt.model_validate_json(message.content)
            session.accept(receipt, query=query, limit=limit)
            receipts.append(receipt)
    if pending:
        raise IntegrityViolation("corpus search call lacks a matching tool reply")
    return tuple(receipts)
