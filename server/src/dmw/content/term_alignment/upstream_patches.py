"""A reviewed change to a pinned module, carried into its upstream source file (M6, the
ontology loop; built provisionally 2026-12-03, awaiting Johannes). Pure.

A module item is canonical Turtle, not the upstream file: the file's layout, order and
comments live only upstream. So the change is not the item's text but its graph delta, from
the change set's base to its head, applied to the file at the commit the module was imported
from. The file keeps every statement the change does not touch, byte for byte. The
statements of a subject the change touches are replaced by that subject's statements in
canonical Turtle, at the place the first of them stood; a subject the change removes loses
its statements; a new subject is appended, each in the file's own line endings. The result
must parse to exactly the expected graph. When it does not, or the file cannot be split into
statements, or a change reaches no named subject, the whole file is the expected graph in
canonical Turtle (`rewritten`), which the pull request says.

A change that removes statements the file does not hold rests on an earlier DMW change that
upstream lacks (a cardinality DMW changed from 1 to 2, now 2 to 3): applied alone it would
leave both 1 and 3, so it is refused until upstream holds the earlier change.
"""

from __future__ import annotations

from collections import defaultdict
from contextlib import suppress
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.terms import BlankNode, Iri
from dmw.content.rdf.turtle_statements import UnsplittableTurtleError, turtle_statements
from dmw.content.rdf.turtle_writer import subject_blocks, turtle_text
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from pydantic import JsonValue

    from dmw.content.rdf.ports import RdfSyntax
    from dmw.content.rdf.terms import RdfTriple, Subject


@dataclass(frozen=True, slots=True)
class PatchedSource:
    text: str
    rewritten: bool
    """True: the file's own text could not be kept, so it is the expected graph in canonical
    Turtle."""


@dataclass(frozen=True, slots=True)
class _Turtle:
    syntax: RdfSyntax
    maximum_triples: int

    def graph(self, text: str) -> CanonicalGraph:
        parsed = self.syntax.parse_turtle(text.encode(), maximum_triples=self.maximum_triples)
        return canonical_graph(parsed.triples, self.syntax)


def patched_source(
    source: str,
    *,
    base: CanonicalGraph,
    head: CanonicalGraph,
    syntax: RdfSyntax,
    maximum_triples: int,
) -> PatchedSource | None:
    """`source`, the upstream file, with the change from `base` to `head`; `None` when the file
    holds that change already. `RDF_SYNTAX_INVALID` when `source` is no Turtle;
    `CONTENT_VERSION_CONFLICT` when the change removes statements the file does not hold."""
    turtle = _Turtle(syntax, maximum_triples)
    parsed = syntax.parse_turtle(source.encode(), maximum_triples=maximum_triples)
    upstream = canonical_graph(parsed.triples, syntax)
    removed = base.triples - head.triples
    target = CanonicalGraph((upstream.triples - removed) | (head.triples - base.triples))
    if target == upstream:
        return None
    if not removed <= upstream.triples:
        owners = _owners(removed - upstream.triples, base.triples) or set()
        raise _earlier_change_missing(sorted(owner.value for owner in owners))
    spliced = _spliced(source, parsed.prefixes, upstream, target, turtle)
    with suppress(DmwError):  # a splice that is no Turtle (a prefix declared after it)
        if spliced is not None and turtle.graph(spliced) == target:
            return PatchedSource(spliced, rewritten=False)
    canonical = turtle_text(target, header_lines=(), prefixes=parsed.prefixes)
    return PatchedSource(canonical, rewritten=True)


def _spliced(
    source: str,
    prefixes: Mapping[str, str],
    upstream: CanonicalGraph,
    target: CanonicalGraph,
    turtle: _Turtle,
) -> str | None:
    """The splice, or `None` where it cannot keep the file's text."""
    newline = "\r\n" if "\r\n" in source else "\n"
    try:
        statements = turtle_statements(source)
    except UnsplittableTurtleError:
        return None
    changed = upstream.triples ^ target.triples
    owners = _owners(changed, upstream.triples | target.triples)
    if owners is None:
        return None
    directives = "\n".join(source[s.start : s.end] for s in statements if s.directive)
    pieces: list[str] = []
    kept_until = 0
    placed: set[Iri] = set()
    for statement in statements:
        if statement.directive:
            continue
        try:
            graph = turtle.graph(f"{directives}\n{source[statement.start : statement.end]}\n")
        except DmwError:
            return None
        hit = {t.subject for t in graph.triples if isinstance(t.subject, Iri)} & owners
        if not hit:
            if graph.triples & changed:
                return None
            continue
        if len(hit) != 1:
            return None
        (owner,) = hit
        pieces.append(source[kept_until : statement.start])
        if owner in placed or not (block := _block(owner, target, prefixes)):
            kept_until = _next_content(source, statement.end)
        else:
            pieces.append(block.replace("\n", newline))
            kept_until = statement.end
        placed.add(owner)
    pieces.append(source[kept_until:])
    added = [
        block.replace("\n", newline)
        for owner in sorted(owners - placed, key=lambda iri: iri.value)
        if (block := _block(owner, target, prefixes))
    ]
    text, gap = "".join(pieces), newline * 2
    return f"{text.rstrip()}{gap}{gap.join(added)}{newline}" if added else text


def _owners(changed: Collection[RdfTriple], triples: Collection[RdfTriple]) -> set[Iri] | None:
    """The named subjects whose statements hold the changed triples, through the blank nodes
    above them; `None` when one reaches no named subject."""
    parents: defaultdict[BlankNode, set[Subject]] = defaultdict(set)
    for triple in triples:
        if isinstance(triple.object, BlankNode):
            parents[triple.object].add(triple.subject)
    owners: set[Iri] = set()
    for triple in changed:
        pending: list[Subject] = [triple.subject]
        seen: set[BlankNode] = set()
        while pending:
            subject = pending.pop()
            if isinstance(subject, Iri):
                owners.add(subject)
            elif subject not in seen:
                seen.add(subject)
                if not parents[subject]:
                    return None
                pending.extend(parents[subject])
    return owners


def _block(owner: Iri, graph: CanonicalGraph, prefixes: Mapping[str, str]) -> str:
    """`owner`'s statements in `graph`, with the blank nodes below it; empty when it has
    none."""
    by_subject: defaultdict[Subject, list[RdfTriple]] = defaultdict(list)
    for triple in graph.triples:
        by_subject[triple.subject].append(triple)
    closure: set[RdfTriple] = set()
    pending: list[Subject] = [owner]
    while pending:
        for triple in by_subject.pop(pending.pop(), ()):
            closure.add(triple)
            if isinstance(triple.object, BlankNode):
                pending.append(triple.object)
    return "\n\n".join(subject_blocks(CanonicalGraph(frozenset(closure)), prefixes=prefixes))


def _earlier_change_missing(subjects: list[str]) -> DmwError:
    named: list[JsonValue] = [*subjects[:20]]
    return DmwError(
        ErrorCode.CONTENT_VERSION_CONFLICT,
        "The change replaces statements an earlier DMW change made, which the upstream file "
        f"does not hold yet ({', '.join(subjects[:3]) or 'unnamed nodes'}): bring that change "
        "upstream and import the module again first.",
        details={"rule": "earlier_change_not_upstream", "subjects": named},
    )


def _next_content(source: str, position: int) -> int:
    """After a dropped statement: past the whitespace that follows it."""
    while position < len(source) and source[position].isspace():
        position += 1
    return position
