"""Short, traceable descriptions derived from one pinned knowledge index."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from .index import KnowledgeIndex


@dataclass(frozen=True)
class ShortDescription:
    iri: str
    text: str
    source_module_id: str | None
    index_sha256: str
    cache_key: str


def describe_term(
    index: KnowledgeIndex,
    iri: str,
    *,
    max_neighbors: int = 3,
) -> ShortDescription:
    """Describe a term without generating new ontology claims.

    The key includes the complete extracted index/config identity, so a changed
    related label or role mapping invalidates a cached description.
    """
    if not 0 <= max_neighbors <= 20:
        raise ValueError("max_neighbors must be between 0 and 20")
    term = index.terms[iri]
    parts = [term.label]
    if term.definition:
        parts.append(term.definition)
    related = [
        index.terms[neighbor].label
        for neighbor, _ in index.neighbors.get(iri, ())
        if neighbor in index.terms
    ][:max_neighbors]
    if related:
        parts.append("Related: " + ", ".join(related))
    payload = json.dumps(
        [index.identity_sha256, iri, max_neighbors],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return ShortDescription(
        iri=iri,
        text=". ".join(parts),
        source_module_id=term.module_id,
        index_sha256=index.identity_sha256,
        cache_key=hashlib.sha256(payload).hexdigest(),
    )
