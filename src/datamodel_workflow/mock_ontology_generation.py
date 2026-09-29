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

:Hospital a owl:Class ;
  rdfs:subClassOf :Kirchliche_Institution ;
  :stringInRGX "domus hosp."@la ;
  :stringInRG "dom. hosp."@la ,
  "hosp."@la ,
  "hosp. paup."@la ;
  rdfs:label "Hospital"@de ;
  skos:altLabel "Spital"@de .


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
@prefix : <http://hisqu.de/rg_ontology/ontology/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:{local_id}_hospital_main a :Hospital ;
    rdfs:label "Hospital Beispielinstanz"@de ;
    :stringInRG "hosp."@la ;
    :stringInRGX "domus hosp."@la ;
    skos:editorialNote "ABox-Testinstanz für die bestehende Klasse :Hospital."@de .

:{local_id}_hospital_neu_main a :Hospital_Neu ;
    rdfs:label "Hospital Neu Beispielinstanz"@de ;
    :stringInRGX "Stringus latinum"@la ;
    skos:editorialNote "ABox-Testinstanz für :Hospital_Neu. Diese Klasse sollte im Workflow mit :Hospital gemerged werden."@de .

:{local_id}_hospitium_test_main a :Hospitium_Test ;
    rdfs:label "Hospitium Beispielinstanz"@de ;
    skos:editorialNote "ABox-Testinstanz für den Review-Kandidaten :Hospitium_Test."@de .

:{local_id}_xyzzorplonisches_pruefkonzept_main a :Xyzzorplonisches_Pruefkonzept ;
    rdfs:label "Xyzzorplonisches Prüfkonzept Beispielinstanz"@de ;
    skos:editorialNote "ABox-Testinstanz für eine neu hinzuzufügende Klasse ohne erwarteten Match."@de .

:{local_id}_neue_unterklasse_von_hospital_main a :Neue_Unterklasse_von_Hospital ;
    rdfs:label "Neue Unterklasse von Hospital Beispielinstanz"@de ;
    skos:editorialNote "ABox-Testinstanz für eine Klasse, deren Superklasse durch ein Merge-Mapping umgeschrieben werden soll."@de .

:{local_id}_amt_main a :Amt ;
    rdfs:label "Beispielamt"@de ;
    skos:editorialNote "ABox-Testinstanz für den Range von :hat_Amt_Neu."@de .

:{local_id}_hospital_neu_main :hat_Amt_Neu :{local_id}_amt_main .

:{local_id}_konflikt_pending_parent_main a :Konflikt_Mit_Pending_Parent ;
    rdfs:label "Konflikt mit pending Parent Beispielinstanz"@de ;
    skos:editorialNote "ABox-Testinstanz für eine Klasse mit potenziell unresolved Superklasse."@de .

:{local_id}_unresolved_tbox_entitaet_main a :Unresolved_TBox_Entitaet ;
    rdfs:label "Unresolved TBox Entität Beispielinstanz"@de ;
    skos:editorialNote "ABox-Testinstanz für eine absichtlich unresolved TBox-Entität."@de .

:{local_id}_konflikt_rejected_parent_main a :Konflikt_Mit_Rejected_Parent ;
    rdfs:label "Konflikt mit rejected Parent Beispielinstanz"@de ;
    skos:editorialNote "ABox-Testinstanz für eine Klasse mit potenziell rejected Superklasse."@de .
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
    """Return tweakable ontology-generation fixture data for synchronous E2E."""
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
