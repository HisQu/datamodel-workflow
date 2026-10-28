"""The core of a pinned closure: the DMW process ontology one content version uses (AR-04;
M-3, M-4, F73; built provisionally, awaiting acceptance). Pure.

Today every closure's core is the file shipped with the server (`PACKAGED_CORE`). The DMW
project's own module (F73) or a project's permitted replacement (M-3) fills the slot later,
through `ModelCores` (`services/context.py`), without a reader changing.
`missing_writer_terms` is M-4's check: the `dmwp:` terms this server writes that a core
does not declare ("update your DMW basis").
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from dmw.content.process.graph.vocabulary import (
    DMWP,
    PROCESS_VOCABULARY_VERSION,
    ProcessVocabulary,
)


class CoreOrigin(StrEnum):
    PACKAGED = "packaged"
    """The file shipped with the server (`dmw-process.ttl`)."""
    PINNED = "pinned"
    """An ontology module of the closure: the DMW project's (F73) or a replacement (M-3)."""


@dataclass(frozen=True, slots=True)
class OntologyCore:
    origin: CoreOrigin
    reference: str
    """The exact version read: the release's name for the shipped file, the module's
    version otherwise (NFR-16)."""
    vocabulary: ProcessVocabulary


PACKAGED_CORE: Final = OntologyCore(CoreOrigin.PACKAGED, PROCESS_VOCABULARY_VERSION, DMWP)

WRITER_TERMS: Final = DMWP.declared - DMWP.abstract - frozenset(DMWP.reserved)
"""The `dmwp:` terms this server writes: every term of its own release but the abstract ones
and those whose item format is not built yet."""


def missing_writer_terms(core: OntologyCore) -> frozenset[str]:
    """The terms this server writes that the core does not declare; none for its own file."""
    return WRITER_TERMS - core.vocabulary.declared
