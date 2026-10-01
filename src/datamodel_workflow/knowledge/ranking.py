"""One deterministic lexical ranker with bounded RDF-neighbor expansion."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal
from collections.abc import Callable

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from .index import KnowledgeIndex, Term

ContextMode = Literal["auto", "full", "ranked"]
TokenCounter = Callable[[str], int]


@dataclass(frozen=True)
class RankedTerm:
    term: Term
    score: float
    reason: str


@dataclass(frozen=True)
class ContextTerm:
    term: Term
    score: float
    reason: str
    tier: Literal["full", "brief"]


@dataclass(frozen=True)
class KnowledgeContext:
    text: str
    terms: tuple[ContextTerm, ...]
    token_count: int
    mode: Literal["full", "ranked"]
    truncated: bool
    identity_sha256: str


def _tokens(value: str) -> set[str]:
    separated = re.sub(r"([a-z])([A-Z])", r"\1 \2", value)
    return {
        token for token in re.findall(r"\w+", separated.casefold()) if len(token) > 1
    }


def _allowed(index: KnowledgeIndex, annotation_only: bool) -> set[str]:
    if annotation_only:
        configured = set(index.config.annotation_class_iris)
        if not configured:
            raise IntegrityViolation("annotation class IRIs must be configured")
        return configured & index.terms.keys()
    return set(index.terms)


def rank_terms(
    index: KnowledgeIndex,
    query_text: str,
    *,
    annotation_only: bool = False,
) -> tuple[RankedTerm, ...]:
    allowed = _allowed(index, annotation_only)
    query = _tokens(query_text)
    scored: dict[str, RankedTerm] = {}
    if not query:
        return ()
    for iri in allowed:
        term = index.terms[iri]
        label_hits = query & _tokens(term.label)
        definition_hits = query & _tokens(term.definition or "")
        iri_hits = query & _tokens(iri.rsplit("/", 1)[-1].rsplit("#", 1)[-1])
        score = float(4 * len(label_hits) + len(definition_hits) + len(iri_hits))
        if term.label.casefold() in query_text.casefold():
            score += 3
        if score:
            reason = (
                "label match"
                if label_hits
                else "definition match"
                if definition_hits
                else "IRI match"
            )
            scored[iri] = RankedTerm(term, score, reason)
    ordered = sorted(scored.values(), key=lambda item: (-item.score, item.term.iri))
    scored = {
        item.term.iri: item for item in ordered[: index.config.max_expanded_terms]
    }
    seeds = ordered[: index.config.max_seed_terms]
    for seed in seeds:
        neighbors = index.neighbors.get(seed.term.iri, ())
        for neighbor_iri, predicate in neighbors[: index.config.max_neighbors_per_term]:
            if neighbor_iri not in allowed or neighbor_iri in scored:
                continue
            if len(scored) >= index.config.max_expanded_terms:
                break
            scored[neighbor_iri] = RankedTerm(
                index.terms[neighbor_iri],
                seed.score * 0.25,
                f"connected via {predicate} to {seed.term.label}",
            )
        if len(scored) >= index.config.max_expanded_terms:
            break
    return tuple(sorted(scored.values(), key=lambda item: (-item.score, item.term.iri)))


def _line(
    index: KnowledgeIndex, item: RankedTerm, tier: Literal["full", "brief"]
) -> str:
    term = item.term
    source = term.module_id or "imported"
    head = f"- {term.label} <{term.iri}> [{term.kind}; {source}]"
    if tier == "brief":
        return head
    details = [head]
    if term.definition:
        details.append(f"  Definition: {term.definition}")
    details.extend(f"  Example: {example}" for example in term.examples)
    details.extend(
        f"  {_local_relation(predicate)}: {index.terms[target].label} <{target}>"
        for target, predicate in index.relations.get(term.iri, ())
    )
    return "\n".join(details)


def _local_relation(iri: str) -> str:
    return iri.rsplit("#", 1)[-1].rsplit("/", 1)[-1] or iri


def select_context(
    index: KnowledgeIndex,
    query_text: str,
    *,
    token_budget: int,
    token_counter: TokenCounter,
    mode: ContextMode = "auto",
    annotation_only: bool = False,
    full_detail_limit: int = 12,
) -> KnowledgeContext:
    """Render full compact own model by default; otherwise rank within budget.

    ``token_counter`` must be the caller's model-aware counter to enforce an
    actual provider budget. Both full and brief tiers count against it.
    """
    if token_budget < 1:
        raise InvalidRequest(
            "context budget must be positive",
            code="knowledge.context.budget_not_positive",
        )
    if full_detail_limit < 0:
        raise InvalidRequest(
            "full detail limit must be nonnegative",
            code="knowledge.context.detail_limit_negative",
        )
    allowed = _allowed(index, annotation_only)
    full = tuple(
        RankedTerm(index.terms[iri], 0.0, "compact full model")
        for iri in sorted(allowed)
        if index.terms[iri].owned
    )
    full_text = "\n".join(_line(index, item, "full") for item in full)
    full_size = token_counter(full_text)
    use_full = mode == "full" or (
        mode == "auto"
        and full_size <= index.config.small_model_token_threshold
        and full_size <= token_budget
    )
    candidates = (
        full
        if use_full
        else rank_terms(index, query_text, annotation_only=annotation_only)[
            : index.config.max_expanded_terms
        ]
    )
    chosen: list[ContextTerm] = []
    lines: list[str] = []
    truncated = False
    for position, item in enumerate(candidates):
        preferred: Literal["full", "brief"] = (
            "full" if use_full or position < full_detail_limit else "brief"
        )
        options: tuple[Literal["full", "brief"], ...] = (
            ("full", "brief") if preferred == "full" else ("brief",)
        )
        selected = False
        for tier in options:
            line = _line(index, item, tier)
            proposed = "\n".join((*lines, line))
            if token_counter(proposed) <= token_budget:
                lines.append(line)
                chosen.append(ContextTerm(item.term, item.score, item.reason, tier))
                selected = True
                break
        if not selected:
            truncated = True
    text = "\n".join(lines)
    return KnowledgeContext(
        text=text,
        terms=tuple(chosen),
        token_count=token_counter(text),
        mode="full" if use_full else "ranked",
        truncated=truncated,
        identity_sha256=index.identity_sha256,
    )
