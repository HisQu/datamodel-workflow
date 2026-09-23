"""Shared merge review values and errors, without I/O."""

from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from rdflib import Graph
from ontology_merging.model import OntologyEntitySet


class MergeReviewError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class TargetOntologyContext:
    version: str
    graph: Graph
    entities: OntologyEntitySet


@dataclass(frozen=True, slots=True)
class MergeApplyResult:
    response: dict[str, Any]
    edited_snippet_turtle: str | None = None
    edited_abox_turtle: str | None = None
