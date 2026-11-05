"""A read-only regest projection of a self-contained ABox and its exact TBox (IM-DOCUMENTS)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from dmw.content.public.process import AboxView
    from dmw.content.public.project import CanonicalGraph, ModelGraph, RdfTriple


@dataclass(frozen=True, slots=True)
class RegestSource:
    key: str
    text: str
    start: int | None
    end: int | None
    parents: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RegestAnchor:
    target: str | None
    source: str | None = None
    start: int | None = None
    end: int | None = None
    quote: str | None = None
    status: Literal["placed", "missing", "invalid", "ambiguous"] = "missing"


@dataclass(frozen=True, slots=True)
class RegestNode:
    key: str
    roles: frozenset[Literal["statement", "part"]]
    classes: tuple[str, ...]
    label: str | None
    anchors: tuple[RegestAnchor, ...]
    members: tuple[RdfTriple, ...]


@dataclass(frozen=True, slots=True)
class RegestRelation:
    source: str
    predicate: str
    target: str
    label: str | None


@dataclass(frozen=True, slots=True)
class RegestView:
    sources: tuple[RegestSource, ...] = ()
    nodes: tuple[RegestNode, ...] = ()
    relations: tuple[RegestRelation, ...] = ()
    triples: tuple[RdfTriple, ...] = ()
    labels: tuple[tuple[str, str], ...] = ()


def project_regest(
    abox: CanonicalGraph, tbox: ModelGraph, profile: AboxView, language: str
) -> RegestView:
    """Derive render input without corpus, extraction-record or term-card reads."""
    del abox, tbox, profile, language
    return RegestView()
