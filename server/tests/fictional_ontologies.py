"""A tiny invented ontology for tests: monks, persons and monasteries that never existed.

`CORE_TURTLE` and `CORE_TURTLE_REFORMATTED` are the same graph written differently: other
order, other layout, `rdf:type` for `a`, and a labelled blank node for the inline one.
"""

from __future__ import annotations

from typing import Final

FICTIONAL_NAMESPACE: Final = "http://example.invalid/fictional#"
PREFIXES: Final = f"""@prefix ex: <{FICTIONAL_NAMESPACE}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
"""

CORE_TURTLE: Final = (
    PREFIXES
    + """
ex:Person a owl:Class ; rdfs:label "Person"@en .
ex:Monk a owl:Class ;
    rdfs:label "Monk"@en ;
    rdfs:subClassOf ex:Person , [ a owl:Restriction ; owl:onProperty ex:livesIn ;
                                   owl:someValuesFrom ex:Monastery ] .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en ; owl:disjointWith ex:Person .
ex:livesIn a owl:ObjectProperty ; rdfs:domain ex:Person ; rdfs:range ex:Monastery .
"""
)

CORE_TURTLE_REFORMATTED: Final = (
    PREFIXES
    + """
ex:livesIn rdfs:range ex:Monastery . ex:livesIn rdfs:domain ex:Person .
ex:livesIn rdf:type owl:ObjectProperty .
_:restriction owl:someValuesFrom ex:Monastery .
ex:Monk rdfs:subClassOf _:restriction .
_:restriction owl:onProperty ex:livesIn .
_:restriction rdf:type owl:Restriction .
ex:Monastery owl:disjointWith ex:Person ; rdfs:label "Monastery"@en ; rdf:type owl:Class .
ex:Monk rdfs:subClassOf ex:Person . ex:Monk rdfs:label "Monk"@en . ex:Monk rdf:type owl:Class .
ex:Person rdfs:label "Person"@en . ex:Person rdf:type owl:Class .
"""
)

EXAMPLES_TURTLE: Final = (
    PREFIXES
    + """
ex:gerold ex:livesIn ex:sonstwo .
ex:sonstwo a ex:Monastery .
"""
)
"""Individuals. `ex:gerold` has no type: only `rdfs:domain` (OWL 2 RL) makes him a Person."""

CONTRADICTING_EXAMPLES_TURTLE: Final = (
    PREFIXES
    + """
ex:hildegard a ex:Monk , ex:Monastery .
"""
)
"""A monk who is also a monastery: disjoint classes, an OWL 2 RL contradiction."""

UNSATISFIABLE_CLASS_TURTLE: Final = (
    PREFIXES
    + """
ex:MonasteryMonk a owl:Class ; rdfs:subClassOf ex:Monk , ex:Monastery .
"""
)

INTERSECTION_CLASS_TURTLE: Final = (
    PREFIXES
    + """
ex:MonasteryPerson a owl:Class ;
    owl:equivalentClass [ a owl:Class ; owl:intersectionOf ( ex:Person ex:Monastery ) ] .
"""
)
"""A class equivalent to the intersection of two disjoint classes (OWL 2 RL scm-int);
the same case as the check A/B harness's `rl-unsat-intersection` fixture."""

PERSON_NAME_SHAPES_TURTLE: Final = (
    PREFIXES
    + """
ex:PersonShape a sh:NodeShape ;
    sh:targetClass ex:Person ;
    sh:property [ sh:path ex:name ; sh:minCount 1 ; sh:message "A person needs a name." ] .
"""
)
"""Persons need a name. Nobody is asserted a Person, so it fails only with inference."""

CLASS_LABEL_SHAPES_TURTLE: Final = (
    PREFIXES
    + """
ex:ClassLabelShape a sh:NodeShape ;
    sh:targetClass owl:Class ;
    sh:property [ sh:path rdfs:label ; sh:minCount 1 ] .
"""
)
"""Every class has a label: a check on the TBox as written."""

PERSONS_QUERY: Final = (
    f"PREFIX ex: <{FICTIONAL_NAMESPACE}> SELECT ?person WHERE {{ ?person a ex:Person }}"
)
GEROLD: Final = f"<{FICTIONAL_NAMESPACE}gerold>"
