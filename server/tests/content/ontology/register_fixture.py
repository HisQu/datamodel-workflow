"""An invented register ontology for the schema graph and slice tests: clerics, monasteries,
grants and registers that never existed. Triggers mimic a register's abbreviations
(`ex:trigger`) and their written-out readings (`ex:written`)."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.model_graph import ModuleGraph, model_graph
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.ontology.model_graph import ModelGraph

EX: Final = "http://example.invalid/register#"
TRIGGER: Final = f"{EX}trigger"
WRITTEN: Final = f"{EX}written"

REGISTER_TURTLE: Final = f"""
@prefix ex: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:trigger a owl:AnnotationProperty .
ex:written a owl:AnnotationProperty .
ex:Agent a owl:Class ; rdfs:label "Agent"@en ;
    rdfs:subClassOf <http://example.invalid/other#Entity> .
ex:Mountain a owl:Class ; rdfs:label "Mon."@en .
ex:Remitter a owl:Class ; rdfs:subClassOf ex:Person ; rdfs:label "Remitter"@en ;
    ex:trigger "rem."@la .
ex:Cleric ex:trigger "ord."@la . ex:Monk ex:trigger "ord."@la . ex:Abbot ex:trigger "ord."@la .
ex:Person a owl:Class ; rdfs:subClassOf ex:Agent ; rdfs:label "Person"@en .
ex:Cleric a owl:Class ; rdfs:subClassOf ex:Person ; rdfs:label "Cleric"@en ;
    skos:altLabel "Clericus"@la ; ex:trigger "cler."@la ; ex:written "clericus"@la .
ex:Monk a owl:Class ; rdfs:label "Monk"@en ; ex:trigger "monach."@la ; ex:written "monachus"@la ;
    skos:definition "A cleric living under a rule in a monastery."@en ;
    rdfs:subClassOf ex:Cleric ,
        [ a owl:Restriction ; owl:onProperty ex:livesIn ; owl:someValuesFrom ex:Monastery ] .
ex:Abbot a owl:Class ; rdfs:subClassOf ex:Monk ; rdfs:label "Abbot"@en ; ex:trigger "abb."@la .
ex:FormerAbbot a owl:Class ; rdfs:subClassOf ex:Monk ; rdfs:label "Former abbot"@en ;
    ex:trigger "olim abb."@la ; owl:deprecated true .
ex:Place a owl:Class ; rdfs:label "Place"@en .
ex:Monastery a owl:Class ; rdfs:subClassOf ex:Place ; rdfs:label "Monastery"@en ;
    ex:trigger "mon."@la ; ex:written "monasterium"@la .
ex:Diocese a owl:Class ; rdfs:subClassOf ex:Place ; rdfs:label "Diocese"@en ;
    ex:trigger "dioc."@la .
ex:Source a owl:Class ; rdfs:label "Source reference"@en .
ex:Register a owl:Class ; rdfs:subClassOf ex:Source ; rdfs:label "Register"@en .
ex:VaticanRegister a ex:Register , owl:NamedIndividual ; rdfs:label "Vatican register"@en ;
    ex:trigger "V" .
ex:Grant a owl:Class ; rdfs:label "Grant"@en .
ex:Indulgence a owl:Class ; rdfs:subClassOf ex:Grant ; rdfs:label "Indulgence"@en ;
    ex:trigger "rem. plen."@la .
ex:livesIn a owl:ObjectProperty ; rdfs:label "lives in"@en ;
    rdfs:domain ex:Person ; rdfs:range ex:Monastery .
ex:belongsTo a owl:ObjectProperty ; rdfs:label "belongs to"@en ;
    rdfs:domain [ owl:unionOf ( ex:Monastery ex:Cleric ) ] ; rdfs:range ex:Diocese .
ex:hasSource a owl:ObjectProperty ; rdfs:label "has source"@en ;
    rdfs:domain ex:Grant ; rdfs:range ex:Source .
ex:hasRecipient a owl:ObjectProperty ; rdfs:label "has recipient"@en ;
    rdfs:domain ex:Grant ; rdfs:range ex:Person .
ex:hasDate a owl:DatatypeProperty ; rdfs:label "has date"@en ;
    rdfs:domain ex:Source ; rdfs:range xsd:date .
"""


def register_model() -> ModelGraph:
    syntax = OxigraphRdfSyntax()
    content = REGISTER_TURTLE.encode()
    parsed = syntax.parse_turtle(content, maximum_triples=10_000)
    blob = hashlib.sha1(content, usedforsecurity=False).hexdigest()
    module = ModuleGraph(
        reference=VersionRef.parse(f"01a15806-d722-75c5-a78e-28ba8305c95a@{blob}"),
        name="register",
        prefixes=dict(parsed.prefixes),
        graph=canonical_graph(parsed.triples, syntax),
    )
    return model_graph([module])
