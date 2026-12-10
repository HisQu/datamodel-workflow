"""The process ontology's renamed classes: each old IRI and the class that replaces it
(audit Q03 and Q10).

Stored item versions keep the IRIs they were written with, history included, and parse
with them, so a replay writes each back byte for byte and keeps its blob id. The type model
(`TypeModel`) and the search filter read an old IRI as its replacement, so the version
still fits. Text that names a class
(queries, shapes, ontology modules, prose) cannot be read that way without changing what it
means; the process ontology upgrade rewrites it, with this table among its old terms
(`upgrades/process_ontology_1/term_map.old_terms`). The ontology declares none of the old
IRIs.

One `old local name: DMWP.term(new name)` row per class, so a replacement the ontology stops
declaring fails when this module is imported. `dmwp:Bindings`, `dmwp:AnnotationSet` and
`dmwp:WorkBoard` keep their IRIs: they only became kinds of their own, so they need no row.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.rdf import Iri

_RENAMED: Final[Mapping[str, Iri]] = {
    # Audit Q03: one version of a curated file, the kind of item stored as an artifact.
    "Artifact": DMWP.term("CuratedFile"),
    # Audit Q10: the statements themselves, not a result record.
    "ExtractionResult": DMWP.term("ExtractedStatements"),
    # Audit Q10: a recorded result by its name, not its content (new in 1.2.0-dev).
    "RecordedResult": DMWP.term("ResultReference"),
    # Audit Q10: kept on the host that ran the step, never on the server.
    "DerivedData": DMWP.term("HostDerivedData"),
    # Audit Q10: records made for each document of a corpus version.
    "DerivedRecords": DMWP.term("CorpusDerivedRecords"),
}

RENAMED_CLASSES: Final[Mapping[str, str]] = MappingProxyType(
    {f"{PROCESS_NAMESPACE}{old}": new.value for old, new in _RENAMED.items()}
)
"""Each old class IRI → the IRI of the class that replaces it."""


def current_class_iri(iri: str) -> str:
    """The class IRI a stored IRI names today: its replacement if it was renamed."""
    return RENAMED_CLASSES.get(iri, iri)
