"""The process ontology's renamed classes: each old IRI and the class that replaces it
(audit Q03 and Q10).

Stored item versions keep the IRIs they were written with, history included. A type
reference (`type_refs.TypeIri`) and the search filter read an old IRI as its replacement,
so a stored version parses and fits, and keeps its bytes and blob id. Text that names a class
(queries, shapes, ontology modules, prose) cannot be read that way without changing what it
means; the process ontology upgrade rewrites it, with this table among its old terms
(`upgrades/process_ontology_1/term_map.old_terms`). The ontology declares none of the old
IRIs.

Empty until the rename sweep, which adds one `old local name: DMWP.term(new name)` row per
class, so a replacement the ontology stops declaring fails when this module is imported.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import PROCESS_NAMESPACE

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.rdf import Iri

_RENAMED: Final[Mapping[str, Iri]] = {}

RENAMED_CLASSES: Final[Mapping[str, str]] = MappingProxyType(
    {f"{PROCESS_NAMESPACE}{old}": new.value for old, new in _RENAMED.items()}
)
"""Each old class IRI → the IRI of the class that replaces it."""


def current_class_iri(iri: str) -> str:
    """The class IRI a stored IRI names today: its replacement if it was renamed."""
    return RENAMED_CLASSES.get(iri, iri)
