from __future__ import annotations

import re

from .ontology_contracts import OntologyGeneratedData, OntologyPrompts


MOCK_EXPLANATION_TEMPLATE = """
Mock ontology generation for regest {regest_id} v{version}. The TBox exercises
RGO-scoped add, merge, reject, passive FCO references, and merge-mapping rewrite
cases for frontend review testing.
""".strip()


MOCK_TBOX = """
@prefix rgo: <https://hisqu.de/rgo#> .
@prefix fco: <https://hisqu.de/fco#> .
@prefix obo: <http://purl.obolibrary.org/obo/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

#################################################################
# Expected state: reject
# Reason: same IRI as an existing target entity in rgo_core.ttl.
#################################################################

rgo:Kirchliche_Institution
    a owl:Class ;
    rdfs:label "Kirchliche Institution"@de ;
    obo:IAO_0000115 "Generated duplicate of the existing ecclesiastical institution class."@en .

#################################################################
# Expected state: merge
# Reason: generated IRI, but same labels as existing rgo:Benefice
# in rgo_events.ttl.
#################################################################

rgo:Benefice_Generated
    a owl:Class ;
    rdfs:subClassOf fco:ActorRole ;
    rdfs:label "Pfründe"@de , "benefice"@en ;
    skos:definition "Generated Definition."@en .

#################################################################
# Expected state: add
# Reason: useful RGO-specific specialization not present in the target.
#################################################################

rgo:MandateFactoid
    a owl:Class ;
    rdfs:subClassOf fco:Factoid ;
    rdfs:label "Mandatsfaktoid"@de , "Mandate factoid"@en ;
    skos:definition "A source-near factoid describing a papal mandate recorded in an RG entry."@en .

#################################################################
# Expected state: add
# Reason: demonstrates reference rewriting from Benefice_Generated
# to rgo:Benefice during planning.
#################################################################

rgo:BeneficeConflictDossier
    a owl:Class ;
    rdfs:subClassOf rgo:Benefice_Generated ;
    rdfs:label "Widerspruchsdossier"@de , "Contradiction dossier"@en ;
    skos:definition "A dossier collecting competing claims about the same benefice."@en .

#################################################################
# Expected state: add
# Reason: references imported/passive vocabulary that should not create
# dangling-reference errors when the operation scope only includes RGO.
#################################################################

rgo:SourceCitationFactoid
    a owl:Class ;
    rdfs:subClassOf fco:Factoid ;
    rdfs:label "Quellenzitat-Faktoid"@de , "Source citation factoid"@en ;
    skos:definition "A factoid centered on citation and source-location evidence."@en .

#################################################################
# Expected state: merge
# Reason: nearly identical to existing rgo:ProvisionEvent in rgo_events.ttl
#################################################################

rgo:ProvisionEvent
    a owl:Class ;
    rdfs:subClassOf fco:Event ;
    rdfs:label "Provisionev"@de , "papal provisions"@en ;
    skos:definition "A papal provision event, in which a cleric is appointed to a benefice"@en .

#################################################################
# Expected state: add
# Reason: exact match with existing obo:IAO_0000115 in rgo_core.ttl. When
# only the RGO namespace is editable, this should not match OBO and should
# instead search similarity with the RGO labels.
#################################################################

rgo:ThisShouldNotMatchWithDefinition
    a owl:AnnotationProperty ;
    rdfs:label "Definition"@de , "definition"@en .
""".strip()


MOCK_ABOX_TEMPLATE = """
@prefix rgo: <https://hisqu.de/rgo#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

rgo:{local_id}_benefice_generated_main a rgo:Benefice_Generated ;
    rdfs:label "Generated benefice example"@en ;
    skos:editorialNote "ABox instance whose class should be rewritten to rgo:Benefice after merge."@en .

rgo:{local_id}_mandate_factoid_main a rgo:MandateFactoid ;
    rdfs:label "Mandate factoid example"@en ;
    skos:editorialNote "ABox instance for an added RGO factoid specialization."@en .

rgo:{local_id}_benefice_conflict_dossier_main a rgo:BeneficeConflictDossier ;
    rdfs:label "Contradiction dossier example"@en ;
    skos:editorialNote "ABox instance for an added class whose superclass is merge-rewritten."@en .

rgo:{local_id}_source_citation_factoid_main a rgo:SourceCitationFactoid ;
    rdfs:label "Source citation factoid example"@en ;
    skos:editorialNote "ABox instance for a passive-FCO-reference add operation."@en .
""".strip()


MOCK_PROMPTS = OntologyPrompts(
    system="Mock ontology generator: no model call was made.",
    user="Return deterministic ontology review data for frontend and API testing.",
)


def _to_local_id(regest_id: str) -> str:
    local_id = re.sub(r"[^A-Za-z0-9_]+", "_", regest_id.strip())
    local_id = local_id.strip("_") or "mock_regest"
    if local_id[0].isdigit():
        return f"i_{local_id}"
    return local_id


def build_mock_ontology_generated_data(
    *,
    regest_id: str,
    version: str,
) -> OntologyGeneratedData:
    """Return tweakable ontology-generation fixture data for /generate_test."""
    return OntologyGeneratedData(
        explanation=MOCK_EXPLANATION_TEMPLATE.format(
            regest_id=regest_id,
            version=version,
        ),
        tbox=MOCK_TBOX,
        abox=MOCK_ABOX_TEMPLATE.format(
            regest_id=regest_id,
            local_id=_to_local_id(regest_id),
        ),
        prompts=MOCK_PROMPTS,
    )
