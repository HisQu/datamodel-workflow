"""OA anchors against the source text D's source graph carries; offsets are code points."""

from __future__ import annotations

from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
from typing import TYPE_CHECKING

from dmw.content.public.project import BlankNode, CanonicalGraph, RdfIri, RdfLiteral
from dmw.data.knowledge.graphs.regest_values import RegestAnchor, RegestSource
from dmw.kernel.dmw_terms import END, ORDINAL, SEGMENT_VERSION_TYPE, START
from dmw.kernel.rdf_vocabularies import DCTERMS, OA, RDF_TYPE, SCHEMA, XSD

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.content.public.project import RdfTriple
    from dmw.kernel.rdf import Iri

type Value = RdfIri | BlankNode | RdfLiteral


class GraphIndex:
    def __init__(self, triples: Iterable[RdfTriple]) -> None:
        self.rows: dict[str, dict[str, tuple[Value, ...]]] = defaultdict(dict)
        for t in CanonicalGraph(frozenset(triples)).sorted_triples():
            row = self.rows[self.key(t.subject)]
            row[t.predicate.value] = (*row.get(t.predicate.value, ()), t.object)

    @staticmethod
    def key(value: Value) -> str:
        if isinstance(value, RdfIri):
            return value.value
        return "_:" + value.label if isinstance(value, BlankNode) else ""

    def objects(self, key: str, predicate: Iri | RdfIri) -> tuple[Value, ...]:
        return self.rows.get(key, {}).get(predicate.value, ())

    def one(self, key: str, predicate: Iri) -> Value | None:
        values = self.objects(key, predicate)
        return values[0] if len(values) == 1 else None

    def integer(self, key: str, predicate: Iri) -> int | None:
        value = self.one(key, predicate)
        if isinstance(value, RdfLiteral) and value.datatype.value in {
            XSD["integer"].value,
            XSD["nonNegativeInteger"].value,
        }:
            try:
                return int(value.lexical_form)
            except ValueError:
                return None
        return None


def sources_in(index: GraphIndex) -> dict[str, RegestSource]:
    sources: dict[str, RegestSource] = {}
    for key in sorted(index.rows):
        text = index.one(key, SCHEMA["text"])
        if isinstance(text, RdfLiteral):
            parents = tuple(index.key(v) for v in index.objects(key, DCTERMS["isPartOf"]))
            kind = index.one(key, SEGMENT_VERSION_TYPE)
            label = kind.lexical_form if isinstance(kind, RdfLiteral) else None
            start, end, ordinal = (index.integer(key, p) for p in (START, END, ORDINAL))
            sources[key] = RegestSource(key, text.lexical_form, start, end, parents, label, ordinal)
    return sources


def targets_of(index: GraphIndex, node: str) -> tuple[str, ...]:
    """A node's OA targets, by key."""
    return tuple(index.key(t) for t in index.objects(node, OA["hasTarget"]))


def anchors_for(
    index: GraphIndex, targets: Sequence[str], sources: dict[str, RegestSource]
) -> tuple[RegestAnchor, ...]:
    """Each target's anchor in the order given; none gives one missing anchor."""
    return tuple(_anchor(index, t, sources) for t in targets) or (RegestAnchor(None),)


def _source_valid(source: RegestSource, sources: dict[str, RegestSource]) -> bool:
    parents: dict[str, tuple[str, ...]] = {}
    pending = [source]
    while pending:
        child = pending.pop()
        if child.key in parents:
            continue
        parents[child.key] = child.parents
        if (
            child.start is None
            or child.end is None
            or child.start < 0
            or child.end - child.start != len(child.text)
        ):
            return False
        for key in child.parents:
            parent = sources.get(key)
            if (
                parent is None
                or parent.start is None
                or parent.end is None
                or not parent.start <= child.start <= child.end <= parent.end
                or child.text != parent.text[child.start - parent.start : child.end - parent.start]
            ):
                return False
            pending.append(parent)
    try:
        tuple(TopologicalSorter(parents).static_order())
    except CycleError:
        return False
    return True


def _quote_matches(index: GraphIndex, selector: str, text: str, start: int, end: int) -> bool:
    for name in ("exact", "prefix", "suffix"):
        values = index.objects(selector, OA[name])
        if not values and name != "exact":
            continue
        if len(values) != 1 or not isinstance(values[0], RdfLiteral):
            return False
        words = values[0].lexical_form
        if (
            (name == "exact" and text[start:end] != words)
            or (name == "prefix" and not text.endswith(words, 0, start))
            or (name == "suffix" and not text.startswith(words, end))
        ):
            return False
    return True


def _anchor(index: GraphIndex, target: str, sources: dict[str, RegestSource]) -> RegestAnchor:
    source_value = index.one(target, OA["hasSource"])
    source_key = index.key(source_value) if source_value is not None else None
    source = sources.get(source_key or "")
    pending = list(index.objects(target, OA["hasSelector"]))
    selectors: set[str] = set()
    while pending:
        selector = index.key(pending.pop())
        if selector not in selectors:
            selectors.add(selector)
            pending.extend(index.objects(selector, OA["refinedBy"]))
    positions = [
        s
        for s in sorted(selectors)
        if RdfIri(OA["TextPositionSelector"].value) in index.objects(s, RDF_TYPE)
    ]
    quotes = [
        s
        for s in sorted(selectors)
        if RdfIri(OA["TextQuoteSelector"].value) in index.objects(s, RDF_TYPE)
    ]
    quote_value = index.one(quotes[0], OA["exact"]) if len(quotes) == 1 else None
    quote = quote_value.lexical_form if isinstance(quote_value, RdfLiteral) else None
    outcome = RegestAnchor(target, source_key, quote=quote)
    if len(positions) > 1 or len(quotes) > 1 or len(index.objects(target, OA["hasSource"])) > 1:
        return RegestAnchor(target, source_key, quote=quote, status="ambiguous")
    if source is None or not selectors:
        return outcome
    if source.start is None or source.end is None or not _source_valid(source, sources):
        return RegestAnchor(target, source_key, quote=quote, status="invalid")
    start, end = (
        (index.integer(positions[0], p) for p in (OA["start"], OA["end"]))
        if positions
        else (None, None)
    )
    if not positions and quote:
        matches = [
            i
            for i in range(len(source.text))
            if source.text.startswith(quote, i)
            and _quote_matches(index, quotes[0], source.text, i, i + len(quote))
        ]
        if len(matches) > 1:
            return RegestAnchor(target, source_key, quote=quote, status="ambiguous")
        if matches:
            start = source.start + matches[0]
            end = start + len(quote)
    if (
        start is None
        or end is None
        or not source.start <= start < end <= source.end
        or (
            quotes
            and (
                not quote
                or not _quote_matches(
                    index, quotes[0], source.text, start - source.start, end - source.start
                )
            )
        )
    ):
        return RegestAnchor(target, source_key, quote=quote, status="invalid")
    return RegestAnchor(target, source_key, start, end, quote, "placed")
