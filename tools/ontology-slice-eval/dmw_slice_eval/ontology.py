"""The ontology under test: a Turtle file read into DMW's own model graph, as the server reads
a project's modules, and gold labels resolved to its IRIs."""

from __future__ import annotations

import hashlib
import unicodedata
from collections import defaultdict
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.model_graph import ModelGraph, ModuleGraph, model_graph
from dmw.content.process.selectors import OntologyTermKind
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from pathlib import Path

MAXIMUM_TRIPLES: Final = 2_000_000
_PROPERTY_KINDS: Final = frozenset(
    {OntologyTermKind.OBJECT_PROPERTY, OntologyTermKind.DATATYPE_PROPERTY}
)


def load_model(path: Path) -> ModelGraph:
    syntax = OxigraphRdfSyntax()
    content = path.read_bytes()
    parsed = syntax.parse_turtle(content, maximum_triples=MAXIMUM_TRIPLES)
    header = f"blob {len(content)}".encode() + bytes(1)
    blob = hashlib.sha1(header + content, usedforsecurity=False).hexdigest()
    reference = VersionRef.parse(f"01a15806-d722-75c5-a78e-28ba8305c95a@{blob}")
    module = ModuleGraph(
        reference=reference,
        name=path.stem,
        prefixes=dict(parsed.prefixes),
        graph=canonical_graph(parsed.triples, syntax),
    )
    return model_graph([module])


def fold(text: str) -> str:
    """Case, spaces, underscores, umlauts and diacritics folded: for gold labels only."""
    text = unicodedata.normalize("NFKC", text).replace("_", " ").casefold()
    text = text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return " ".join(text.split())


class LabelResolver:
    """Gold label → IRI, by any label or the local name, preferring the expected kind."""

    __slots__ = ("_by_fold", "_model")

    def __init__(self, model: ModelGraph) -> None:
        self._model = model
        self._by_fold: defaultdict[str, set[str]] = defaultdict(set)
        for iri, term in model.terms.items():
            local = iri.rsplit("/", 1)[-1].rsplit("#", 1)[-1]
            for name in (*(label.text for label in term.labels), local):
                self._by_fold[fold(name)].add(iri)

    def resolve(self, label: str, *, property_expected: bool) -> str | None:
        found = self._by_fold.get(fold(label), set())
        kinds = {
            iri
            for iri in found
            if (self._model.terms[iri].kind in _PROPERTY_KINDS) == property_expected
        }
        chosen = kinds or found
        return min(chosen) if chosen else None
