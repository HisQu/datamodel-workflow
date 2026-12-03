"""A reviewed change to a pinned module, placed into its upstream source file (M6, the ontology
loop; built provisionally 2026-12-03, awaiting Johannes). Pure.

A module item is canonical Turtle, not the upstream file, which its people write by hand, with
their own layout and comments. So the change is not the item's text but operations on values:
in each slot (a named term and a predicate) the values the change set removes and adds, from
its base to its head; a value is an IRI, a literal or a blank node with all it holds. Each is
applied to the file as it is at the commit the module was imported from, compared as the
import read it (line endings made LF):

- an operation the file holds already is skipped;
- a removed value is taken out of the statement that holds it, which is re-laid alone in
  canonical layout with its slot's added values, and named (`relaid`);
- other added values of a term in the file are a new statement after its last one; those of a
  new term are appended.

Every byte outside a re-laid statement stays, line endings included. A change that cannot be
placed exactly is refused (`CONTENT_VERSION_CONFLICT`, `_Refusal`) and its statement named, to
be edited upstream by hand.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.terms import BlankNode, Iri, RdfTriple
from dmw.content.rdf.turtle_statements import UnsplittableTurtleError, turtle_statements
from dmw.content.rdf.turtle_writer import subject_blocks
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.rdf.ports import RdfSyntax
    from dmw.content.rdf.terms import Subject, Term
    from dmw.content.rdf.turtle_statements import TurtleStatement

type _Value = Term | frozenset[RdfTriple]
"""An IRI or literal, or a blank node object as all triples it holds, its own included."""
type _Slot = tuple[Iri, Iri]
type _Slots = defaultdict[_Slot, set[_Value]]


class _Refusal(StrEnum):
    """Why a change cannot be placed exactly; the member's name is the registry rule."""

    NO_NAMED_OWNER = "no named term holds it"
    EARLIER_CHANGE_NOT_UPSTREAM = (
        "it replaces a value an earlier DMW change made, which upstream lacks"
    )
    UNSPLITTABLE = "its statements cannot be told apart"
    COMMENTED_STATEMENT = "it holds a comment"
    NOT_EXACT = "the result is not the expected graph"


@dataclass(frozen=True, slots=True)
class PatchedSource:
    text: str
    relaid: tuple[str, ...]
    """The statements re-laid in canonical layout, as `<term> (line N)`."""


@dataclass(frozen=True, slots=True)
class _Turtle:
    syntax: RdfSyntax
    maximum_triples: int
    path: str

    def parsed(self, text: str) -> tuple[CanonicalGraph, Mapping[str, str]]:
        """As the import reads a file: line endings made LF."""
        lf = text.replace("\r\n", "\n").replace("\r", "\n")
        parsed = self.syntax.parse_turtle(lf.encode(), maximum_triples=self.maximum_triples)
        return canonical_graph(parsed.triples, self.syntax), parsed.prefixes

    def refused(self, refusal: _Refusal, slot: _Slot | None, line: int | None) -> DmwError:
        where = "" if slot is None else f" to {slot[0].value} {slot[1].value}"
        at = "" if line is None else f", line {line}"
        return DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            f"DMW cannot place the change{where} in {self.path}{at} exactly: {refusal}. Edit that "
            "statement upstream by hand.",
            details={
                "rule": refusal.name.lower(),
                "path": self.path,
                "subject": None if slot is None else slot[0].value,
                "predicate": None if slot is None else slot[1].value,
                "line": line,
            },
        )


def patched_source(  # noqa: PLR0913 - the change and how to read it, by keyword
    source: str,
    *,
    base: CanonicalGraph,
    head: CanonicalGraph,
    syntax: RdfSyntax,
    maximum_triples: int,
    path: str,
) -> PatchedSource | None:
    """`source`, the upstream file at `path`, with the change from `base` to `head`; `None` when
    it holds every operation already. `RDF_SYNTAX_INVALID` when `source` is no Turtle."""
    turtle = _Turtle(syntax, maximum_triples, path)
    upstream, _ = turtle.parsed(source)
    removals, additions = _operations(base, head, upstream, turtle)
    if not removals and not additions:
        return None
    target = CanonicalGraph((upstream.triples - _triples(removals)) | _triples(additions))
    text, relaid = _placed(source, removals, additions, turtle)
    if turtle.parsed(text)[0] != target:
        first = next(iter(removals or additions))
        raise turtle.refused(_Refusal.NOT_EXACT, first, None)
    return PatchedSource(text, relaid)


def _operations(
    base: CanonicalGraph, head: CanonicalGraph, upstream: CanonicalGraph, turtle: _Turtle
) -> tuple[_Slots, _Slots]:
    """The values to remove that upstream holds, and those to add it lacks, by slot."""
    before, after, held = _slots(base), _slots(head), _slots(upstream)
    if (base.triples ^ head.triples) - _triples(before) - _triples(after):
        raise turtle.refused(_Refusal.NO_NAMED_OWNER, None, None)
    removals: _Slots = defaultdict(set)
    additions: _Slots = defaultdict(set)
    for slot in sorted(before.keys() | after.keys(), key=lambda s: (s[0].value, s[1].value)):
        removed, added = before[slot] - after[slot], after[slot] - before[slot]
        if removed - held[slot] and added - held[slot]:
            raise turtle.refused(_Refusal.EARLIER_CHANGE_NOT_UPSTREAM, slot, None)
        if removed & held[slot]:
            removals[slot] = removed & held[slot]
        if added - held[slot]:
            additions[slot] = added - held[slot]
    return removals, additions


def _placed(
    source: str, removals: _Slots, additions: _Slots, turtle: _Turtle
) -> tuple[str, tuple[str, ...]]:
    """The file with the operations placed, and the statements it re-laid."""
    newline = "\r\n" if "\r\n" in source else "\n"
    try:
        statements = turtle_statements(source)
    except UnsplittableTurtleError:
        raise turtle.refused(_Refusal.UNSPLITTABLE, None, None) from None
    edits: list[tuple[int, int, str]] = []
    relaid: list[str] = []
    pending = {slot: set(values) for slot, values in additions.items()}
    last_of: dict[Iri, TurtleStatement] = {}
    directives: list[str] = []
    for statement in statements:
        span = source[statement.start : statement.end]
        if statement.directive:
            directives.append(span)
            continue
        graph, prefixes = turtle.parsed("\n".join([*directives, span]))
        own = _slots(graph)
        line = source.count("\n", 0, statement.start) + 1
        last_of.update((slot[0], statement) for slot in own)
        hit = [slot for slot, values in removals.items() if values & own.get(slot, set())]
        if not hit:
            continue
        if statement.commented:
            raise turtle.refused(_Refusal.COMMENTED_STATEMENT, hit[0], line)
        owner = hit[0][0]
        moved_in = {slot: pending.pop(slot) for slot in list(pending) if slot[0] == owner}
        kept = (graph.triples - _triples(removals)) | _triples(moved_in)
        if block := _block(kept, prefixes, newline):
            edits.append((statement.start, statement.end, block))
            relaid.append(f"{owner.value} (line {line})")
        else:
            edits.append((statement.start, _past_space(source, statement.end), ""))
    by_owner: defaultdict[Iri, dict[_Slot, set[_Value]]] = defaultdict(dict)
    for slot, values in pending.items():
        by_owner[slot[0]][slot] = values
    _, all_prefixes = turtle.parsed("\n".join(directives))
    appended: list[str] = []
    for owner, slots in sorted(by_owner.items(), key=lambda entry: entry[0].value):
        block = _block(_triples(slots), all_prefixes, newline)
        if (last := last_of.get(owner)) is None:
            appended.append(block)
        else:
            at = _line_after(source, last.end)
            edits.append((at, at, f"{newline}{block}{newline}"))
    text = _edited(source, edits)
    if appended:
        gap = newline * 2
        text = f"{text.rstrip()}{gap}{gap.join(appended)}{newline}"
    return text, tuple(relaid)


def _slots(graph: CanonicalGraph) -> _Slots:
    """The graph's values by slot: each named subject's objects, a blank node as all it holds."""
    by_subject: defaultdict[Subject, list[RdfTriple]] = defaultdict(list)
    for triple in graph.triples:
        by_subject[triple.subject].append(triple)
    slots: _Slots = defaultdict(set)
    for triple in graph.triples:
        if isinstance(triple.subject, Iri):
            slots[triple.subject, triple.predicate].add(_value(triple, by_subject))
    return slots


def _value(triple: RdfTriple, by_subject: Mapping[Subject, list[RdfTriple]]) -> _Value:
    if not isinstance(triple.object, BlankNode):
        return triple.object
    held = {triple}
    pending: list[Subject] = [triple.object]
    seen: set[Subject] = set()
    while pending:
        if (node := pending.pop()) not in seen:
            seen.add(node)
            for inner in by_subject.get(node, ()):
                held.add(inner)
                if isinstance(inner.object, BlankNode):
                    pending.append(inner.object)
    return frozenset(held)


def _triples(slots: Mapping[_Slot, Iterable[_Value]]) -> frozenset[RdfTriple]:
    return frozenset(
        triple
        for (subject, predicate), values in slots.items()
        for value in values
        for triple in (
            value if isinstance(value, frozenset) else (RdfTriple(subject, predicate, value),)
        )
    )


def _block(triples: frozenset[RdfTriple], prefixes: Mapping[str, str], newline: str) -> str:
    blocks = subject_blocks(CanonicalGraph(triples), prefixes=prefixes)
    return "\n\n".join(blocks).replace("\n", newline)


def _line_after(source: str, position: int) -> int:
    """Where a new statement goes after one ending at `position`: the next line, past a comment
    that ends this one; at `position` itself when another statement follows on its line."""
    newline = source.find("\n", position)
    rest = source[position : len(source) if newline < 0 else newline].strip()
    if rest and not rest.startswith("#"):
        return position
    return len(source) if newline < 0 else newline + 1


def _past_space(source: str, position: int) -> int:
    """After a removed statement: past the whitespace that follows it."""
    while position < len(source) and source[position].isspace():
        position += 1
    return position


def _edited(source: str, edits: list[tuple[int, int, str]]) -> str:
    pieces, kept_until = [], 0
    for start, end, replacement in sorted(edits):
        pieces += [source[kept_until:start], replacement]
        kept_until = end
    return "".join([*pieces, source[kept_until:]])
