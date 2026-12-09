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
- other added values of a term in the file are folded into its statements, inserted just
  before a closing `.`: onto the object list that ends a statement where it is the value's
  predicate, otherwise as a new predicate at the end of the term's first statement. Where
  that first statement holds a comment, they are a new statement after its last one instead;
  those of a new term are appended.

Written values follow the file's indentation, and an object list longer than a line of
about 100 characters is written one object per line. Every byte outside a re-laid statement
stays, line endings included. A change that cannot be
placed exactly is refused (`CONTENT_VERSION_CONFLICT`, `_Refusal`) and its statement named, to
be edited upstream by hand.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.subject_closures import held_by, triples_by_subject
from dmw.content.rdf.terms import BlankNode, Iri, RdfTriple
from dmw.content.rdf.turtle_statements import UnsplittableTurtleError, turtle_statements
from dmw.content.rdf.turtle_writer import INDENT, property_list, subject_blocks
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from dmw.content.rdf.ports import RdfSyntax
    from dmw.content.rdf.terms import Subject, Term
    from dmw.content.rdf.turtle_statements import TurtleStatement

type _Value = Term | frozenset[RdfTriple]
"""An IRI or literal, or a blank node object as all triples it holds, its own included."""
type _Slot = tuple[Iri, Iri]
type _Slots = defaultdict[_Slot, set[_Value]]
_WRAP_WIDTH: Final = 100
"""Object lists whose line would pass this are written one object per line."""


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
    held_by: defaultdict[Iri, list[_Held]] = defaultdict(list)
    directives: list[str] = []
    for statement in statements:
        span = source[statement.start : statement.end]
        if statement.directive:
            directives.append(span)
            continue
        graph, prefixes = turtle.parsed("\n".join([*directives, span]))
        own = _slots(graph)
        line = source.count("\n", 0, statement.start) + 1
        for subject in dict.fromkeys(slot[0] for slot in own):
            held_by[subject].append(_Held(statement, "\n".join(directives)))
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
    _, all_prefixes = turtle.parsed("\n".join(directives))
    appended = _added(
        source,
        pending=pending,
        held_by=held_by,
        prefixes=all_prefixes,
        turtle=turtle,
        edits=edits,
    )
    text = _edited(source, edits)
    if appended:
        gap = newline * 2
        text = f"{text.rstrip()}{gap}{gap.join(appended)}{newline}"
    return text, tuple(relaid)


def _added(  # noqa: PLR0913 - the file, what to add and where its terms stand
    source: str,
    *,
    pending: Mapping[_Slot, set[_Value]],
    held_by: Mapping[Iri, list[_Held]],
    prefixes: Mapping[str, str],
    turtle: _Turtle,
    edits: list[tuple[int, int, str]],
) -> list[str]:
    """Places the values added to terms the file holds into `edits`, folded where it can be
    and a new statement after the term's last one where not; the blocks of new terms, to
    append."""
    newline = "\r\n" if "\r\n" in source else "\n"
    by_owner: defaultdict[Iri, dict[_Slot, set[_Value]]] = defaultdict(dict)
    for slot, values in pending.items():
        by_owner[slot[0]][slot] = values
    appended: list[str] = []
    for owner, slots in sorted(by_owner.items(), key=lambda entry: entry[0].value):
        block = _block(_triples(slots), prefixes, newline)
        if not (held := held_by.get(owner)):
            appended.append(block)
        elif (folded := _folded(source, owner, held, slots, turtle)) is not None:
            edits.extend(folded)
        else:
            at = _line_after(source, held[-1].statement.end)
            edits.append((at, at, f"{newline}{block}{newline}"))
    return appended


@dataclass(frozen=True, slots=True)
class _Held:
    """A statement that holds values of a named term, and the directives before it."""

    statement: TurtleStatement
    directives: str


def _folded(
    source: str, owner: Iri, held: list[_Held], slots: Mapping[_Slot, set[_Value]], turtle: _Turtle
) -> list[tuple[int, int, str]] | None:
    """`owner`'s added values folded into its statements, every byte of them kept: a value of
    the predicate whose object list ends a statement onto that list, the others as new
    predicates at the end of the term's first statement, each inserted just before the closing
    `.`. None when that first statement holds a comment or a fold is not exact."""
    if held[0].statement.commented:
        return None
    newline = "\r\n" if "\r\n" in source else "\n"
    remaining = dict(slots)
    pieces: defaultdict[int, list[str]] = defaultdict(list)
    placed: defaultdict[int, dict[_Slot, set[_Value]]] = defaultdict(dict)
    for index, entry in enumerate(held):
        if entry.statement.commented:
            continue
        own, prefixes = turtle.parsed(f"{entry.directives}\n{_span(source, entry)}")
        for slot in [slot for slot in remaining if slot in _slots(own)]:
            piece = _onto_list(owner, {slot: remaining[slot]}, prefixes, _indent(source, entry))
            if _exact(source, entry, piece, {slot: remaining[slot]}, turtle):
                pieces[index].append(piece)
                placed[index][slot] = remaining.pop(slot)
                break  # one object list ends a statement
    if remaining:
        _, prefixes = turtle.parsed(held[0].directives)
        indent = _indent(source, held[0])
        lists = property_list(
            CanonicalGraph(_triples(remaining)),
            owner,
            prefixes=prefixes,
            indent=indent,
            first_column=len(indent),
            wrap_width=_WRAP_WIDTH,
        )
        pieces[0].append(f" ;\n{indent}{lists}")
        placed[0].update(remaining)
    edits: list[tuple[int, int, str]] = []
    for index, texts in sorted(pieces.items()):
        insertion = "".join(texts)
        if not _exact(source, held[index], insertion, placed[index], turtle):
            return None
        at = _closing(source, held[index].statement)
        edits.append((at, at, insertion.replace("\n", newline)))
    return edits


def _onto_list(
    owner: Iri, slot: Mapping[_Slot, set[_Value]], prefixes: Mapping[str, str], indent: str
) -> str:
    """The slot's values as more objects of the list that ends a statement, one per line."""
    lists = property_list(
        CanonicalGraph(_triples(slot)),
        owner,
        prefixes=prefixes,
        indent=indent,
        first_column=_WRAP_WIDTH,  # more than one object: one per line
        wrap_width=_WRAP_WIDTH,
    )
    return f" ,\n{indent}{INDENT}{lists.split(' ', 1)[1]}"


def _exact(
    source: str, entry: _Held, insertion: str, slots: Mapping[_Slot, set[_Value]], turtle: _Turtle
) -> bool:
    """Whether the statement with `insertion` holds exactly its triples and the slots' values."""
    at = _closing(source, entry.statement)
    changed = source[entry.statement.start : at] + insertion + source[at : entry.statement.end]
    before, _ = turtle.parsed(f"{entry.directives}\n{_span(source, entry)}")
    try:
        after, _ = turtle.parsed(f"{entry.directives}\n{changed}")
    except DmwError:
        return False
    return after == CanonicalGraph(before.triples | _triples(slots))


def _span(source: str, entry: _Held) -> str:
    return source[entry.statement.start : entry.statement.end]


def _closing(source: str, statement: TurtleStatement) -> int:
    """Where a fold goes: before the closing `.` and the spaces just before it."""
    at = statement.end - 1
    while at > statement.start and source[at - 1] in " \t":
        at -= 1
    return at


def _indent(source: str, entry: _Held) -> str:
    """The statement's predicate indent: its least indented later line, not counting lines
    inside a long (triple-quoted) literal; INDENT for one line."""
    lines = _code_lines(_span(source, entry).replace("\r\n", "\n"))[1:]
    indents = [line[: len(line) - len(line.lstrip())] for line in lines if line.strip()]
    return min(indents, key=len) if indents else INDENT


def _code_lines(text: str) -> list[str]:
    """The lines of Turtle `text` that start outside a long literal."""
    kept: list[str] = []
    line_start, inside, position = 0, False, 0
    long_quote: str | None = None
    while position <= len(text):
        if position == len(text) or text[position] == "\n":
            if not inside:
                kept.append(text[line_start:position])
            line_start, inside, position = position + 1, long_quote is not None, position + 1
            continue
        if long_quote is not None:
            if text[position] == "\\":
                position += 2
            elif text.startswith(long_quote, position):
                long_quote, position = None, position + 3
            else:
                position += 1
            continue
        position, long_quote = _past_token(text, position)
    return kept


def _past_token(text: str, position: int) -> tuple[int, str | None]:
    """Past what starts at `position` outside a long literal, and the quote of a long literal
    it opens: a short string or an IRI to its close on its line, a comment to its line end."""
    char = text[position]
    if text.startswith(('"""', "'''"), position):
        return position + 3, text[position : position + 3]
    closing = {'"': '"', "'": "'", "<": ">"}.get(char)
    if closing is not None:
        end = position + 1
        while end < len(text) and text[end] not in (closing, "\n"):
            end += 2 if text[end] == "\\" else 1
        return (end + 1 if end < len(text) and text[end] == closing else end), None
    if char == "#":
        newline = text.find("\n", position)
        return (len(text) if newline < 0 else newline), None
    return position + 1, None


def _slots(graph: CanonicalGraph) -> _Slots:
    """The graph's values by slot: each named subject's objects, a blank node as all it holds."""
    by_subject = triples_by_subject(graph.triples)
    slots: _Slots = defaultdict(set)
    for triple in graph.triples:
        if isinstance(triple.subject, Iri):
            slots[triple.subject, triple.predicate].add(_value(triple, by_subject))
    return slots


def _value(triple: RdfTriple, by_subject: Mapping[Subject, Sequence[RdfTriple]]) -> _Value:
    if not isinstance(triple.object, BlankNode):
        return triple.object
    return frozenset({triple}) | held_by(triple.object, by_subject)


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
    blocks = subject_blocks(CanonicalGraph(triples), prefixes=prefixes, wrap_width=_WRAP_WIDTH)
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
