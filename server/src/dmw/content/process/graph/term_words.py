"""The words of the DMW process ontology's terms, as the web app names them (V23, AR-07).
Pure.

Each `dmwp:` term and each literal type the core lists (`dmwp:literalType`) with its labels
and definitions (`obo:IAO_0000115`) in every language the core gives. A term's label is its
`skos:prefLabel` where it has one (the word a view shows, such as "agent step"), else its
`rdfs:label` (the class's exact name, such as "agent step definition"; F95, W-09). The
literal types' labels are the core's declarations of those external terms (light MIREOT).
The web app shows them in its language and keeps no copy. Also the class of each item kind
and step kind, so a view that knows only a kind names it by its class.

The core is the one a closure uses (`ontology_core.py`). Today every closure's core is the
shipped file (`PACKAGED_CORE`), so one read serves every project; a per-closure read passes
its own core to `term_words`.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.item_classes import KIND_CLASSES, STEP_KIND_CLASSES
from dmw.content.process.graph.ontology_core import PACKAGED_CORE
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import RDFS_NAMESPACE
from dmw.content.rdf.terms import Iri as SyntaxIri
from dmw.content.rdf.terms import Literal as SyntaxLiteral
from dmw.content.term_alignment.vocabulary_index import ReferenceText

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.process.graph.ontology_core import OntologyCore
    from dmw.content.project.item_kinds import ProjectItemKind

_LABEL: Final = f"{RDFS_NAMESPACE}label"
_PREFERRED_LABEL: Final = "http://www.w3.org/2004/02/skos/core#prefLabel"
_DEFINITION: Final = "http://purl.obolibrary.org/obo/IAO_0000115"
_MAXIMUM_TRIPLES: Final = 10_000


@dataclass(frozen=True, slots=True)
class TermWords:
    iri: str
    labels: tuple[ReferenceText, ...]
    definitions: tuple[ReferenceText, ...]


@dataclass(frozen=True, slots=True)
class CoreTermWords:
    core: str
    """The exact core read (NFR-16)."""
    terms: tuple[TermWords, ...]
    """By IRI."""
    item_kinds: Mapping[ProjectItemKind, str]
    step_kinds: Mapping[str, str]
    """By step definition `kind`: `agent`, `human`, `tool`."""


def term_words(core: OntologyCore) -> CoreTermWords:
    vocabulary = core.vocabulary
    named = {vocabulary.term(name).value for name in vocabulary.declared}
    named.update(vocabulary.literal_types)
    labels: defaultdict[str, set[ReferenceText]] = defaultdict(set)
    preferred: defaultdict[str, set[ReferenceText]] = defaultdict(set)
    definitions: defaultdict[str, set[ReferenceText]] = defaultdict(set)
    parsed = OxigraphRdfSyntax().parse_turtle(vocabulary.turtle, maximum_triples=_MAXIMUM_TRIPLES)
    for triple in parsed.triples:
        subject, object_ = triple.subject, triple.object
        if not isinstance(subject, SyntaxIri) or subject.value not in named:
            continue
        if not isinstance(object_, SyntaxLiteral):
            continue
        text = ReferenceText(text=object_.lexical_form, language=object_.language)
        if triple.predicate.value == _LABEL:
            labels[subject.value].add(text)
        elif triple.predicate.value == _PREFERRED_LABEL:
            preferred[subject.value].add(text)
        elif triple.predicate.value == _DEFINITION:
            definitions[subject.value].add(text)
    return CoreTermWords(
        core=core.reference,
        terms=tuple(
            TermWords(
                iri=iri,
                labels=_ordered(preferred[iri] or labels[iri]),
                definitions=_ordered(definitions[iri]),
            )
            for iri in sorted(named)
        ),
        item_kinds={kind: iri.value for kind, iri in KIND_CLASSES.items()},
        step_kinds={kind: iri.value for kind, iri in STEP_KIND_CLASSES.items()},
    )


@cache
def packaged_term_words() -> CoreTermWords:
    """The shipped core's words, read once: the file does not change while the server runs."""
    return term_words(PACKAGED_CORE)


def _ordered(texts: Iterable[ReferenceText]) -> tuple[ReferenceText, ...]:
    return tuple(sorted(texts, key=lambda text: (text.language or "", text.text)))
