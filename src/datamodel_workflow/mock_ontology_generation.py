from __future__ import annotations

import re

from .ontology_contracts import OntologyGeneratedData, OntologyPrompts


MOCK_EXPLANATION_TEMPLATE = """
Mock ontology generation for regest {regest_id} v{version}. The TBox adds a few
activity and actor classes; the ABox instantiates a compact regest graph for
frontend review testing.
""".strip()


MOCK_TBOX = """
@prefix : <https://regesta-imperii.de/ontology#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

:Treueeid_Leistung a owl:Class ;
    rdfs:subClassOf :Aktivitaet ;
    rdfs:label "Treueid Leistung"@de ;
    :stringInRG "prestandi iuramentum fidelitatis"@la ,
        "recipiendi eiusdem iuramentum fidelitatis"@la ;
    skos:definition "Ein Ereignis, bei dem eine Person einer anderen Person oder Institution einen Treueeid leistet."@de .

:Palliumverleihung a owl:Class ;
    rdfs:subClassOf :Aktivitaet ;
    rdfs:label "Palliumverleihung"@de ;
    :stringInRG "assignandi eidem pallium"@la ;
    skos:definition "Ein Ereignis, bei dem das Pallium als Zeichen der metropolitanen Gewalt einem Erzbischof zugewiesen oder übergeben wird."@de .

:Kirchenadministration a owl:Class ;
    rdfs:subClassOf :Aktivitaet ;
    rdfs:label "Kirchenadministration"@de ;
    :stringInRG "administrandi eccl."@la ;
    skos:definition "Eine Aktivität der administrativen Leitung einer kirchlichen Institution."@de .

:Besetzung_Kirche a owl:Class ;
    rdfs:subClassOf :Aktivitaet ;
    rdfs:label "Besetzung (Kirche)"@de ;
    :stringInRG "occupando ecclesiam"@la ;
    skos:definition "Ein Ereignis der gewaltsamen oder unrechtmäßigen Inbesitznahme einer kirchlichen Institution."@de .

:Vollmachtenuebertragung a owl:Class ;
    rdfs:subClassOf :Gnadenerweis .

:Absolution a owl:Class ;
    rdfs:subClassOf :Gnadenerweis .

:Pfruendenvergabe a owl:Class ;
    rdfs:subClassOf :Gnadenerweis .

:Mandat a owl:Class ;
    rdfs:subClassOf :Gnadenerweis .

:Gnadenerweis a owl:Class ;
    rdfs:subClassOf :Aktivitaet .

:Aktivitaet a owl:Class ;
    rdfs:subClassOf :Ereignis .

:Ereignis a owl:Class .

:Person a owl:Class ;
    rdfs:subClassOf :Akteur .

:Papst a owl:Class ;
    rdfs:subClassOf :Kirchliches_Amt .

:Erzbischof a owl:Class ;
    rdfs:subClassOf :Bischof .

:Bischof a owl:Class ;
    rdfs:subClassOf :Kirchliches_Amt .

:Kirchliches_Amt a owl:Class ;
    rdfs:subClassOf :Amt .

:Amt a owl:Class .

:Kirche a owl:Class ;
    rdfs:subClassOf :Kirchliche_Institution .

:Kirchliche_Institution a owl:Class ;
    rdfs:subClassOf :Institution .

:Institution a owl:Class ;
    rdfs:subClassOf :Akteur .

:Akteur a owl:Class .

:Regest a owl:Class ;
    rdfs:subClassOf :RG-Strukturelement .

:RG-Strukturelement a owl:Class .

:Quellenbeleg a owl:Class .

:Fundstelle a owl:Class .

:ist_zentrales_Ereignis_in a owl:ObjectProperty .
:ist_nachgeordnetes_Ereignis_in a owl:ObjectProperty .
:hat_Beteiligten a owl:ObjectProperty .
:hat_Petenten a owl:ObjectProperty .
:hat_Kommissionsempfaenger a owl:ObjectProperty .
:hat_Gnadengewaehrer a owl:ObjectProperty .
:hat_Gegenstand a owl:ObjectProperty .
:bezieht_sich_auf a owl:ObjectProperty .
:hat_Quellenbeleg a owl:ObjectProperty .
:hat_Fundstelle a owl:ObjectProperty .
:hat_Amt a owl:ObjectProperty .
:hat_RG-ID a owl:DatatypeProperty .
:hat_Datum a owl:DatatypeProperty .
:hat_Namen a owl:DatatypeProperty .
:stringInRG a owl:DatatypeProperty .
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
