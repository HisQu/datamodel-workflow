"""DMW's terms vocabulary `dmwt:` (identifiers.md ID-2, ID-6), each term DMW writes as a
constant, declared in `dmw-terms.ttl` (a test ties the two).

The alignment terms a proposed ontology term records its reference alignment with, the two
classes DMW writes into a check run's context graphs, and those graphs' fixed IRIs, so
reviewed shapes can name them (checks.md TA-2, TA-3); and the terms of knowledge data's
provenance and release graphs (K-3, K-5, W-13): activity types, roles, recorded values and a
released document's classes and properties. The kernel holds it because project content
builds the check requests, knowledge data writes the graphs, and both run on it.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.kernel.rdf import Iri
from dmw.kernel.released_ontologies import released_ontology

DMWT_NAMESPACE: Final = "https://w3id.org/hisqu/dmw/terms#"
DMW_TERMS_VOCABULARY_NAME: Final = "DMW terms vocabulary"
DMW_TERMS_TURTLE: Final = released_ontology("dmw-terms").turtle
"""The declarations of DMW's terms the server ships: their release, or between releases the
pre-release after it (W-12); every model request includes them, unless the version develops
its own (check_requests.py)."""


def _term(name: str) -> Iri:
    return Iri(f"{DMWT_NAMESPACE}{name}")


NO_REFERENCE_MATCH: Final = _term("noReferenceMatch")
ATTESTED_IN: Final = _term("attestedIn")
PARENT_DIFFERENCE: Final = _term("parentDifference")
NEW_TERM: Final = _term("NewTerm")
"""In the change context: a term declared at a change set's head but not at its base."""
TRIGGER_PROPERTY: Final = _term("TriggerProperty")
"""In a context graph: a property whose values are a term's trigger forms."""

AGENT_TURN: Final = _term("AgentTurn")
HUMAN_REVIEW: Final = _term("HumanReview")
CARRY_FORWARD: Final = _term("CarryForward")
ACCEPTANCE: Final = _term("Acceptance")
RUN: Final = _term("Run")
STEP_RUN: Final = _term("StepRun")
MERGE: Final = _term("Merge")
APPROVAL: Final = _term("Approval")
TOOL_CALL: Final = _term("ToolCall")
"""The activity types (`skos:Concept`s, as `dcterms:type`; V6 rules out local run classes)."""
COVERS_VERSION: Final = _term("coversVersion")
"""An approval's or a merge's link to the version at its head of each changed item its review
decision covered."""
GIVEN_VALUE: Final = _term("GivenValue")
SELECTOR_VALUE: Final = _term("SelectorValue")
"""Where a value a step run used came from when no Thread entry holds it (`skos:Concept`s, as
its `dcterms:type`): the run gave it, or a binding's selector computed it."""


class ProvenanceRole(StrEnum):
    """The `prov:hadRole` of a qualified association; the value is the association IRI's path
    segment (`KnowledgeIris.association`)."""

    AGENT = "agent"
    """The software agent that carried out a turn (D15, D21: an agent runs an LLM)."""
    HOST = "host"
    CONNECTOR = "connector"
    REQUESTER = "requester"
    PARTICIPANT = "participant"
    REVIEWER = "reviewer"
    CURATOR = "curator"

    @property
    def iri(self) -> Iri:
        return _term(f"{self.value.capitalize()}Role")


INPUT_DIGEST: Final = _term("inputDigest")
SERVER_VERSION: Final = _term("serverVersion")
REQUESTED_LLM: Final = _term("requestedLlm")
USED_LLM: Final = _term("usedLlm")
AGENT_NAME: Final = _term("agentName")
AGENT_VERSION: Final = _term("agentVersion")
CHANGE_SET_ID: Final = _term("changeSetId")
PROVENANCE_MAPPING: Final = _term("provenanceMapping")
"""The plain values provenance and a dataset version record."""

DOCUMENT_VERSION: Final = _term("DocumentVersion")
SEGMENT_VERSION: Final = _term("SegmentVersion")
SEGMENT_TYPE: Final = _term("segmentType")
ORDINAL: Final = _term("ordinal")
START: Final = _term("start")
END: Final = _term("end")
"""A released document's graph (K-5); its text is `schema:text`."""

REFERENCE_VOCABULARIES_GRAPH: Final = "urn:dmw:check-graph:reference-vocabularies"
CHANGE_CONTEXT_GRAPH: Final = "urn:dmw:check-graph:change-context"
