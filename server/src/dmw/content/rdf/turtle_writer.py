"""Write a canonical graph as canonical Turtle (content spec D-9). Pure.

The same graph and prefixes always give the same text, and parsing that text gives the
same canonical graph again (the form is a fixed point). Subjects, predicates and objects
follow one fixed order (`terms.term_sort_key`, `rdf:type` first as `a`). A blank node used
once as an object, and not part of a cycle, is written inline as `[ … ]`; a well-formed
`rdf:List` as `( … )`; any other blank node gets a short label in order of appearance.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.terms import (
    RDF_FIRST,
    RDF_NIL,
    RDF_REST,
    RDF_TYPE,
    XSD_STRING,
    BlankNode,
    Iri,
    Literal,
    escaped_string,
    iri_text,
    term_sort_key,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.rdf.canonical_graphs import CanonicalGraph
    from dmw.content.rdf.terms import Subject, Term

INDENT: Final = "    "
_PLAIN_LOCAL_NAME: Final = re.compile(r"(?:[A-Za-z0-9_][A-Za-z0-9_-]*)?")
"""Local names written as prefixed names: a safe subset of Turtle's PN_LOCAL."""

type _PropertyGroups = list[tuple[Iri, list[Term]]]


def turtle_text(
    graph: CanonicalGraph, *, header_lines: Sequence[str], prefixes: Mapping[str, str]
) -> str:
    """The whole document: `# ` header comments, sorted prefixes, then the triples."""
    sections = ["\n".join(f"# {line}" for line in header_lines)] if header_lines else []
    if prefixes:
        sections.append(
            "\n".join(
                f"@prefix {prefix}: {iri_text(Iri(namespace))} ."
                for prefix, namespace in sorted(prefixes.items())
            )
        )
    sections.extend(subject_blocks(graph, prefixes=prefixes))
    return "\n\n".join(sections) + "\n"


def subject_blocks(
    graph: CanonicalGraph, *, prefixes: Mapping[str, str], wrap_width: int | None = None
) -> list[str]:
    """The graph's statements alone, one canonical block per subject, written with
    `prefixes` but declaring none: for text spliced into a document that declares them.
    With `wrap_width`, an object list whose line would pass that many characters is written
    one object per line, indented one step further, as hand-written files are; canonical
    Turtle (`turtle_text`) never wraps, so stored items keep their form."""
    return _TurtleWriter(graph, _PrefixTable.of(prefixes), wrap_width).subject_blocks()


def property_list(  # noqa: PLR0913 - one subject's lists and where they stand, by keyword
    graph: CanonicalGraph,
    subject: Subject,
    *,
    prefixes: Mapping[str, str],
    indent: str,
    first_column: int,
    wrap_width: int,
) -> str:
    """`subject`'s predicate-object lists alone, without the subject or the closing `.`: the
    first starts at `first_column`, each other on its own line at `indent`, long object lists
    wrapped as `subject_blocks` wraps them. For lists folded into a statement a file holds."""
    writer = _TurtleWriter(graph, _PrefixTable.of(prefixes), wrap_width)
    return writer.property_list(subject, indent, first_column)


@dataclass(frozen=True, slots=True)
class _PrefixTable:
    namespaces: tuple[tuple[str, str], ...]
    """(prefix, namespace), the longest namespace first, so the most specific one wins."""

    @classmethod
    def of(cls, prefixes: Mapping[str, str]) -> _PrefixTable:
        return cls(tuple(sorted(prefixes.items(), key=lambda entry: (-len(entry[1]), entry[0]))))

    def iri(self, iri: Iri) -> str:
        for prefix, namespace in self.namespaces:
            if iri.value.startswith(namespace):
                local_name = iri.value[len(namespace) :]
                if _PLAIN_LOCAL_NAME.fullmatch(local_name) is not None:
                    return f"{prefix}:{local_name}"
        return iri_text(iri)


class _TurtleWriter:
    def __init__(
        self, graph: CanonicalGraph, prefix_table: _PrefixTable, wrap_width: int | None = None
    ) -> None:
        self._prefix_table = prefix_table
        self._wrap_width = wrap_width
        properties: defaultdict[Subject, defaultdict[Iri, list[Term]]] = defaultdict(
            lambda: defaultdict(list)
        )
        self._object_references: Counter[BlankNode] = Counter()
        for triple in graph.triples:
            properties[triple.subject][triple.predicate].append(triple.object)
            if isinstance(triple.object, BlankNode):
                self._object_references[triple.object] += 1
        self._properties: dict[Subject, _PropertyGroups] = {
            subject: [
                (predicate, sorted(objects, key=term_sort_key))
                for predicate, objects in sorted(
                    groups.items(), key=lambda group: (group[0] != RDF_TYPE, group[0].value)
                )
            ]
            for subject, groups in properties.items()
        }
        self._written: set[BlankNode] = set()
        self._labels: dict[BlankNode, str] = {}

    def subject_blocks(self) -> list[str]:
        subjects = sorted(self._properties, key=term_sort_key)
        roots = [
            subject
            for subject in subjects
            if isinstance(subject, Iri) or self._object_references[subject] != 1
        ]
        blocks = [self._subject_block(subject) for subject in roots]
        # Blank nodes still unwritten are on a cycle of single references; one gets a label.
        # Checked one by one: writing one marks the rest of its cycle as written.
        for subject in subjects:
            if isinstance(subject, BlankNode) and subject not in self._written:
                blocks.append(self._subject_block(subject))  # noqa: PERF401
        return blocks

    def _subject_block(self, subject: Subject) -> str:
        if isinstance(subject, BlankNode):
            self._written.add(subject)
            subject_text = self._label(subject)
        else:
            subject_text = self._prefix_table.iri(subject)
        lists = self.property_list(subject, INDENT, len(subject_text) + 1)
        return f"{subject_text} {lists} ."

    def property_list(self, subject: Subject, indent: str, first_column: int) -> str:
        parts: list[str] = []
        column = first_column
        for predicate, objects in self._properties.get(subject, []):
            head = f"{self._predicate(predicate)} "
            written, labels = set(self._written), dict(self._labels)
            texts = [self._object(object_, indent) for object_ in objects]
            part = head + " , ".join(texts)
            if self._wraps(part, column, len(texts)):
                # Again at the wrapped objects' own indent, so an inline `[ … ]` closes there.
                self._written, self._labels = written, labels
                wrapped = indent + INDENT
                texts = [self._object(object_, wrapped) for object_ in objects]
                part = head + f" ,\n{wrapped}".join(texts)
            parts.append(part)
            column = len(indent)
        return f" ;\n{indent}".join(parts)

    def _wraps(self, part: str, column: int, objects: int) -> bool:
        width = column + len(part.split("\n", 1)[0])
        return self._wrap_width is not None and objects > 1 and width > self._wrap_width

    def _predicate(self, predicate: Iri) -> str:
        return "a" if predicate == RDF_TYPE else self._prefix_table.iri(predicate)

    def _object(self, term: Term, indent: str) -> str:
        match term:
            case Iri():
                return self._prefix_table.iri(term)
            case Literal():
                return self._literal(term)
            case BlankNode():
                return self._blank_node_object(term, indent)

    def _blank_node_object(self, node: BlankNode, indent: str) -> str:
        if not self._inlinable(node):
            return self._label(node)
        list_items = self._list_items(node)
        if list_items is not None:
            return "( " + " ".join(self._object(item, indent) for item in list_items) + " )"
        self._written.add(node)
        if node not in self._properties:
            return "[]"
        inner_indent = indent + INDENT
        inner = self.property_list(node, inner_indent, len(inner_indent))
        return f"[\n{inner_indent}{inner}\n{indent}]"

    def _list_items(self, head: BlankNode) -> list[Term] | None:
        """The items if `head` starts a well-formed list of single-use nodes; marks them
        written. `None` (and nothing marked) otherwise."""
        items: list[Term] = []
        nodes: list[BlankNode] = []
        node: Term = head
        while node != RDF_NIL:
            if not isinstance(node, BlankNode) or not self._inlinable(node) or node in nodes:
                return None
            groups = dict(self._properties.get(node, []))
            if set(groups) != {RDF_FIRST, RDF_REST} or any(len(v) != 1 for v in groups.values()):
                return None
            nodes.append(node)
            items.append(groups[RDF_FIRST][0])
            node = groups[RDF_REST][0]
        self._written.update(nodes)
        return items

    def _inlinable(self, node: BlankNode) -> bool:
        return self._object_references[node] == 1 and node not in self._written

    def _label(self, node: BlankNode) -> str:
        label = self._labels.get(node)
        if label is None:
            label = f"_:b{len(self._labels) + 1}"
            self._labels[node] = label
        return label

    def _literal(self, literal: Literal) -> str:
        quoted = f'"{escaped_string(literal.lexical_form)}"'
        if literal.language is not None:
            return f"{quoted}@{literal.language}"
        if literal.datatype == XSD_STRING:
            return quoted
        return f"{quoted}^^{self._prefix_table.iri(literal.datatype)}"
