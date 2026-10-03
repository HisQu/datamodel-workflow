"""Bounded runtime cache around the pure ontology viewer projection."""

from __future__ import annotations
import time
from collections import OrderedDict
from typing import Any
from rdflib import Graph
from ..core.content_hash import utf8_sha256
from datamodel_workflow.datamodel.views.rdf import (
    build_ontology_viewer_model_from_graph,
)

VIEWER_CACHE_MAX = 16
VIEWER_CACHE_TTL_SECONDS = 15 * 60
VIEWER_CACHE: OrderedDict[str, dict[str, Any]] = OrderedDict()
VIEWER_CACHE_TIMESTAMPS: dict[str, float] = {}


def clear_viewer_cache() -> None:
    VIEWER_CACHE.clear()
    VIEWER_CACHE_TIMESTAMPS.clear()


def _prune_viewer_cache(*, now: float | None = None) -> None:
    current_time = time.monotonic() if now is None else now
    for cache_key, created_at in list(VIEWER_CACHE_TIMESTAMPS.items()):
        if current_time - created_at > VIEWER_CACHE_TTL_SECONDS:
            VIEWER_CACHE.pop(cache_key, None)
            VIEWER_CACHE_TIMESTAMPS.pop(cache_key, None)

    while len(VIEWER_CACHE) > VIEWER_CACHE_MAX:
        cache_key, _ = VIEWER_CACHE.popitem(last=False)
        VIEWER_CACHE_TIMESTAMPS.pop(cache_key, None)


def build_ontology_viewer_model(
    *,
    ttl_content: str,
    branch: str,
    version: str,
) -> dict[str, Any]:
    """
    Parse TTL content, collect ontology entities and their relations (subclass,
    subproperty, domain, range) as well as labels/definitions. Then return a structured
    model with owl:Thing, owl:topObjectProperty, owl:topDataProperty and a synthetic top-level annotation property as roots and the extracted entities as children
    spanning the ontology
    """
    ttl_hash = utf8_sha256(
        ttl_content or ""
    )  # cache by content hash to avoid re-parsing
    cache_key = ttl_hash
    _prune_viewer_cache()
    cached = VIEWER_CACHE.get(cache_key)
    if cached is not None:
        VIEWER_CACHE.move_to_end(cache_key)
        return {
            **cached,
            "source": {
                **cached["source"],
                "branch": branch,
                "version": version,
            },
        }

    graph = Graph().parse(data=ttl_content, format="turtle")
    model = build_ontology_viewer_model_from_graph(
        graph=graph,
        ttl_content=ttl_content,
        ttl_hash=ttl_hash,
        branch=branch,
        version=version,
    )
    VIEWER_CACHE[cache_key] = {
        **model,
        "source": {
            **model["source"],
            "branch": "",
            "version": "",
        },
    }
    VIEWER_CACHE_TIMESTAMPS[cache_key] = time.monotonic()
    _prune_viewer_cache()
    return model
