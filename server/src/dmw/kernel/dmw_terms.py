"""DMW's terms vocabulary, as far as checks need it (checks.md TA-2, TA-3).

The alignment terms a proposed ontology term records its reference alignment with, the
two classes DMW writes into a check run's context graphs, and those graphs' fixed IRIs, so
reviewed shapes can name them. The namespace is the final one of identifiers.md ID-2; the
provenance terms (`KnowledgeIris.term`) move here with ID-6. The kernel holds it because
project content builds the requests and knowledge data runs them.
"""

from __future__ import annotations

from typing import Final

from dmw.kernel.rdf import Iri
from dmw.kernel.released_ontologies import released_ontology

DMWT_NAMESPACE: Final = "https://w3id.org/hisqu/dmw/terms#"
DMW_TERMS_VOCABULARY_NAME: Final = "DMW terms vocabulary"
DMW_TERMS_TURTLE: Final = released_ontology("dmw-terms").turtle
"""The declarations of the alignment terms, as released (checked by its digest); every model
request includes them, unless the version develops its own (check_requests.py)."""

NO_REFERENCE_MATCH: Final = Iri(f"{DMWT_NAMESPACE}noReferenceMatch")
ATTESTED_IN: Final = Iri(f"{DMWT_NAMESPACE}attestedIn")
PARENT_DIFFERENCE: Final = Iri(f"{DMWT_NAMESPACE}parentDifference")
NEW_TERM: Final = Iri(f"{DMWT_NAMESPACE}NewTerm")
"""In the change context: a term declared at a change set's head but not at its base."""
TRIGGER_PROPERTY: Final = Iri(f"{DMWT_NAMESPACE}TriggerProperty")
"""In a context graph: a property whose values are a term's trigger forms."""

REFERENCE_VOCABULARIES_GRAPH: Final = "urn:dmw:check-graph:reference-vocabularies"
CHANGE_CONTEXT_GRAPH: Final = "urn:dmw:check-graph:change-context"
