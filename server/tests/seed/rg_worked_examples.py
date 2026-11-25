"""RG's seeded worked examples, recorded as DMW records statements (K-9), for the regest page's
proof that it equals Daniel's viewer on his own Turtle.

Each of Daniel's anchored nodes (a factoid, a reading or a mention: what has `oa:hasTarget`)
becomes one statement with its selectors as evidence; the vita and each of its parts one
statement on the part's whole text; a conclusion one statement on its premises' words. A
statement's triples are its node's own with what only that node reaches; the next anchored
node, part or vita is referred to, not repeated. An entity identification is one statement on the
words of what it shares a node with. The selectors' triples go, since DMW keeps
spans as evidence, and so does the parts' text, since the corpus holds it. DMW refuses blank
nodes, so they and Daniel's `rgi:` individuals get the result's local names."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import PROV, RDF

if TYPE_CHECKING:
    from rdflib.term import Node

EXAMPLES: Final = Path(__file__).resolve().parents[2] / "seed/rg/rg-derived/items/few-shot-examples"
WORKED_EXAMPLES: Final = ("rg-iii-01482-johannes-zadelman", "rg-vi-02029-henricus-sculteti")
"""III 01482 (Daniel's example of 23 Nov) and VI 02029, whose two distinct vacancies and
entities named in head and regest catch both doubling and over-merging."""
FCO: Final = Namespace("https://hisqu.de/fco#")
RGO: Final = Namespace("https://hisqu.de/rgo#")
RGI: Final = Namespace("https://hisqu.de/rgi#")
OA: Final = Namespace("http://www.w3.org/ns/oa#")
C4O: Final = Namespace("http://purl.org/spar/c4o/")


@dataclass(frozen=True)
class Recorded:
    """One statement: its triples, and its spans as (part index, start, end) in that part's text."""

    triples: tuple[tuple[Node, Node, Node], ...]
    spans: tuple[tuple[int, int, int], ...]


@dataclass(frozen=True)
class WorkedExample:
    native: Graph
    texts: tuple[str, ...]
    """The head's text, then each regest's, as the converter cuts them."""
    statements: tuple[Recorded, ...]


def local_name(node: Node) -> Node:
    """The result's local name for a blank node or one of Daniel's `rgi:` individuals."""
    if isinstance(node, BNode):
        return URIRef(f"urn:dmw:entity:seed-{node}")
    if isinstance(node, URIRef) and str(node).startswith(str(RGI)):
        return URIRef("urn:dmw:entity:" + str(node).removeprefix(str(RGI)))
    return node


def worked_example(name: str) -> WorkedExample:
    example = json.loads((EXAMPLES / f"{name}.json").read_bytes())
    graph = Graph().parse(data=example["output_turtle"], format="turtle")
    (vita,) = graph.subjects(RDF.type, RGO.PetitionerVita)
    head = graph.value(vita, RGO.hasVitaHead)
    assert head is not None
    parts = [head, *sorted(graph.objects(vita, RGO.hasRegesta), key=str)]
    texts = tuple(str(graph.value(part, C4O.hasContent)) for part in parts)
    assert list(texts) == example["input_text"].splitlines(), "the parts are the entry's lines"
    anchored = sorted(set(graph.subjects(OA.hasTarget, None)), key=str)
    # A run is referred to by what it generated, not repeated in each: a statement keeps its link.
    referred = {*anchored, *parts, vita, *graph.objects(None, PROV.wasGeneratedBy)}

    def own(root: Node) -> tuple[tuple[Node, Node, Node], ...]:
        found, todo, seen = [], [root], {root}
        while todo:
            node = todo.pop()
            for predicate, value in graph.predicate_objects(node):
                if predicate in (OA.hasTarget, C4O.hasContent):
                    continue
                found.append((local_name(node), predicate, local_name(value)))
                reaches = predicate != RDF.type and (value, None, None) in graph
                if reaches and value not in referred and value not in seen:
                    seen.add(value)
                    todo.append(value)
        return tuple(sorted(found))

    def spans(node: Node) -> tuple[tuple[int, int, int], ...]:
        source = graph.value(node, FCO.hasSource)
        assert source is not None
        part = parts.index(source)
        found = set()
        for target in graph.objects(node, OA.hasTarget):
            for selector in graph.objects(target, OA.hasSelector):
                start, end = graph.value(selector, OA.start), graph.value(selector, OA.end)
                if start is not None and end is not None:
                    found.add((part, int(str(start)), int(str(end))))
        return tuple(sorted(found))

    def premises(node: Node) -> set[Node]:
        found, todo = set(), [node]
        while todo:
            for premise in graph.objects(todo.pop(), PROV.wasDerivedFrom):
                if premise not in found:
                    found.add(premise)
                    todo.append(premise)
        return found & set(anchored)

    statements = [Recorded(own(node), spans(node)) for node in anchored]
    statements += [
        Recorded(own(part), ((index, 0, len(texts[index])),)) for index, part in enumerate(parts)
    ]
    statements.append(Recorded(own(vita), ((0, 0, len(texts[0])),)))
    concluded = {*graph.subjects(FCO.assertsEvent, None), *graph.subjects(FCO.assertsState, None)}
    for node in sorted(concluded - set(anchored), key=str):
        statements.append(
            Recorded(own(node), tuple(sorted({s for p in premises(node) for s in spans(p)})))
        )
    for node in sorted(set(graph.subjects(FCO.identifiedFrom, None)), key=str):
        # An identification is said by the words of what it shares a node with: its entity's
        # mentions and the statements about that entity.
        linked = _nodes(own(node)) - {local_name(node)}
        said = {s for a in anchored if _nodes(own(a)) & linked for s in spans(a)}
        statements.append(Recorded(own(node), tuple(sorted(said))))
    return WorkedExample(graph, texts, tuple(s for s in statements if s.spans))


def _nodes(triples: tuple[tuple[Node, Node, Node], ...]) -> set[Node]:
    """The individuals the triples relate, not their classes or values."""
    return {
        term
        for subject, predicate, value in triples
        if predicate != RDF.type
        for term in (subject, value)
        if not isinstance(term, Literal)
    }
