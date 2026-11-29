"""Immutable render input: shared/cyclic references remain edges, unplaced data stays visible."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from dmw.content.public.project import RdfTriple  # noqa: TC001 - TypeAdapter needs this at runtime.


@dataclass(frozen=True, slots=True)
class RegestSource:
    key: str
    text: str
    start: int | None
    end: int | None
    parents: tuple[str, ...]
    kind: str | None = None
    ordinal: int | None = None
    segment_path: str | None = None
    """The read document's segment this source is, by its path; `None` for the document itself
    and for a source that is none of its segments."""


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
class GraphStatement:
    """Members as N-Triples lines in the writer's order; what it shows as is the view's call."""

    number: int
    key: str
    note: str
    members: tuple[str, ...]
    anchors: tuple[RegestAnchor, ...]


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
