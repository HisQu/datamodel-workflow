from __future__ import annotations

import re

from .ontology_contracts import OntologyGeneratedData, OntologyPrompts


MOCK_EXPLANATION_TEMPLATE = """
Mock ontology generation for regest {regest_id} v{version}. The TBox adds a few
activity and actor classes; the ABox instantiates a compact regest graph for
frontend review testing.
""".strip()


MOCK_TBOX = """
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

#################################################################
# Expected state: reject
# Grund: gleiche IRI wie bestehende Zielentität :Hospital.
#################################################################

:Hospital a owl:Class ;
    rdfs:label "Hospital"@de ;
    skos:definition "Testduplikat mit bereits existierender IRI."@de ;
    skos:altLabel "Spital"@de ;
    :stringInRGX "domus hosp."@la .


#################################################################
# Expected state: merge
# Grund: andere IRI, aber identisches rdfs:label zu bestehendem :Hospital.
#################################################################

:Hospital_Neu a owl:Class ;
    rdfs:label "Hospital"@de ;
    skos:definition "Neue generierte Klasse mit identischem Label zu einer bestehenden Klasse."@de ;
    rdfs:range xsd:string ;
    rdfs:domain owl:Thing ;
    :stringInRGX "Stringus latinum"@la.


#################################################################
# Expected state: review
# Grund: rdfs:label ist ähnlich zu Hospital, aber nicht identisch.
# Jaro-Winkler('Hospitium', 'Hospital') liegt typischerweise im Review-Bereich.
#################################################################

:Hospitium_Test a owl:Class ;
    rdfs:label "Hospitium"@de ;
    skos:definition "Absichtlich ähnliches Label, um einen unsicheren Kandidaten zu erzeugen."@de .


#################################################################
# Expected state: add
# Grund: Label sollte keine sinnvolle lexikalische Entsprechung in der
# Zielontologie haben.
#################################################################

:Xyzzorplonisches_Pruefkonzept a owl:Class ;
    rdfs:label "Xyzzorplonisches Prüfkonzept"@de ;
    skos:definition "Absichtlich künstliche Testklasse ohne erwarteten Match."@de .

#################################################################
# Additional workflow test entities
#################################################################

:Neue_Unterklasse_von_Hospital a owl:Class ;
  rdfs:subClassOf :Hospital_Neu ;
  rdfs:label "Neue Unterklasse von Hospital"@de ;
  skos:definition "Testklasse, deren Superklasse durch ein Merge-Mapping umgeschrieben werden soll."@de .


:hat_Amt_Neu a owl:ObjectProperty ;
  rdfs:subPropertyOf owl:topObjectProperty ;
  rdfs:domain :Hospital_Neu ;
  rdfs:range :Amt ;
  rdfs:label "hat Amt"@de ;
  skos:definition "Testproperty, deren Domain durch ein Merge-Mapping umgeschrieben werden soll."@de .


:Konflikt_Mit_Pending_Parent a owl:Class ;
  rdfs:subClassOf :Unresolved_TBox_Entitaet ;
  rdfs:label "Konflikt mit pending Parent"@de ;
  skos:definition "Diese Klasse erzeugt einen Dangling-Reference-Konflikt, wenn die referenzierte Superklasse nicht entschieden wurde."@de .


:Unresolved_TBox_Entitaet a owl:Class ;
  rdfs:label "Unresolved TBox Entität"@de ;
  skos:definition "Diese Klasse bleibt absichtlich ohne UserDecision."@de .


:Konflikt_Mit_Rejected_Parent a owl:Class ;
  rdfs:subClassOf :Hospitium_Test ;
  rdfs:label "Konflikt mit rejected Parent"@de ;
  skos:definition "Diese Klasse erzeugt einen Dangling-Reference-Konflikt, wenn die referenzierte Superklasse rejected wurde."@de .

:TestLiteral a xsd:string ;
  rdfs:label "Test Literal"@de ;
  skos:definition "Ein Testliteral, um zu überprüfen, dass Literale korrekt ignoriert werden."@de .
""".strip()


MOCK_ABOX_TEMPLATE = """
@prefix : <https://regesta-imperii.de/ontology#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

:{local_id}_regest_main a :Regest ;
    :hat_RG-ID "{regest_id}" ;
    :hat_Quellenbeleg :{local_id}_quellenbeleg_1 .

:{local_id}_person_adolf_von_nassau a :Person ;
    :hat_Namen "Adolf von Nassau"@de ;
    :hat_Amt :{local_id}_amt_erzbischof_mainz .

:{local_id}_amt_erzbischof_mainz a :Erzbischof ;
    :bezieht_sich_auf :{local_id}_institution_kirche_mainz .

:{local_id}_institution_kirche_mainz a :Kirche .

:{local_id}_person_gregor_xi a :Person ;
    :hat_Namen "Gregor XI."@de ;
    :hat_Amt :Papst .

:{local_id}_event_absolution a :Absolution ;
    :ist_zentrales_Ereignis_in :{local_id}_regest_main ;
    :hat_Beteiligten :{local_id}_person_adolf_von_nassau ;
    :hat_Gnadengewaehrer :{local_id}_person_gregor_xi ;
    :hat_Gegenstand :{local_id}_event_besetzung .

:{local_id}_event_besetzung a :Besetzung_Kirche ;
    :ist_nachgeordnetes_Ereignis_in :{local_id}_regest_main ;
    :hat_Beteiligten :{local_id}_person_adolf_von_nassau ;
    :hat_Gegenstand :{local_id}_institution_kirche_mainz .

:{local_id}_event_pallium a :Palliumverleihung ;
    :ist_zentrales_Ereignis_in :{local_id}_regest_main ;
    :hat_Beteiligten :{local_id}_person_adolf_von_nassau .

:{local_id}_quellenbeleg_1 a :Quellenbeleg ;
    :hat_Datum "1379-04-16"^^xsd:date ;
    :hat_Fundstelle :{local_id}_fundstelle_1 .

:{local_id}_fundstelle_1 a :Fundstelle ;
    skos:editorialNote "Mock fundstelle for ontology generation testing."@en .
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
