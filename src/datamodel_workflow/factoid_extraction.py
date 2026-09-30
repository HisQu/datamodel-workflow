from __future__ import annotations

import re
from typing import Any
from rdflib import Graph, Namespace, RDF, RDFS, URIRef, Literal, BNode
from rdflib.namespace import XSD
from .annotation_spans import infer_annotation_spans

RG = Namespace("https://hisqu.de/ontology#")
XSD = Namespace("http://www.w3.org/2001/XMLSchema#")
RGI = Namespace("https://hisqu.de/data/rg-A/")
PROV = Namespace("http://www.w3.org/ns/prov#")
SCHEMA = Namespace("https://schema.org/")
OA = Namespace("http://www.w3.org/ns/oa#")

title_card = str("""
#################################################################
#  Provenance (PROV-O)
#################################################################
""")

entities_card = str("""
#----------------------------------------------------------------
#  Entities
#----------------------------------------------------------------
""")

agents_card = str("""
#----------------------------------------------------------------
#  Agents
#----------------------------------------------------------------
""")

activities_card = str("""
#----------------------------------------------------------------
#  Activities
#----------------------------------------------------------------
""")

factoids_card = str("""
#----------------------------------------------------------------
#  Factoids
#----------------------------------------------------------------
""")


def _generate_prefix_string(extracted_prefixes: list[str]) -> str:
    """
    Generates the prefix part of the Turtle output.
    """

    prefixes = []

    for p in extracted_prefixes:
        if p in prefixes:
            continue
        prefixes.append(p)
    return str("\n".join(prefixes)) + "\n\n"

def _seperate_prefixes_entities(graph: Graph) -> tuple[list[str], str]:
    """
    Seperates the prefixes from the entities in the Turtle output.
    """

    ttl = graph.serialize(format="turtle")
    lines = ttl.splitlines()

    prefix_lines = []
    entity_lines = []

    for line in lines:
        if line.startswith("@prefix"):
            prefix_lines.append(line)
        else:
            entity_lines.append(line)

    return prefix_lines, str("\n".join(entity_lines))


def _collect_factoid_annotation_candidates(
    graph: Graph,
    factoid_uri: URIRef,
    regest_text: str,
    ) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []

    def add_candidate_from_literal(
        literal_text: str,
        *,
        resource: URIRef,
        predicate: URIRef,
        source: str,
        source_priority: int,
    ) -> None:
        literal_text = literal_text.strip()
        if not literal_text:
            return

        # Vollständiger Literal-Text steht direkt in der Quelle
        if literal_text in regest_text:
            tokens = re.findall(
                r"[\wÀ-ÖØ-öø-ÿ]+\.?",
                literal_text,
                flags=re.UNICODE,
            )

            candidates.append(
                {
                    "value": literal_text,
                    "resource": str(resource),
                    "predicate": str(predicate),
                    "source": source,
                    "source_priority": source_priority,
                    "token_count": len(tokens),
                }
            )
            return

        tokens = re.findall(
            r"[\wÀ-ÖØ-öø-ÿ]+\.?",
            literal_text,
            flags=re.UNICODE,
        )

        matches: list[dict[str, Any]] = []

        # Alle zusammenhängenden Tokenfolgen untersuchen
        for length in range(len(tokens), 0, -1):
            for start_idx in range(0, len(tokens) - length + 1):
                token_slice = tokens[start_idx:start_idx + length]
                candidate = " ".join(token_slice)

                if candidate not in regest_text:
                    continue

                # Keine belanglosen Einzelwörter verwenden
                if length == 1:
                    normalized = candidate.rstrip(".")
                    if len(normalized) < 4:
                        continue

                matches.append(
                    {
                        "value": candidate,
                        "resource": str(resource),
                        "predicate": str(predicate),
                        "source": source,
                        "source_priority": source_priority,
                        "token_count": length,
                    }
                )

        candidates.extend(matches)

    def inspect_resource(
        resource: URIRef,
        source: str,
        source_priority: int,
    ) -> None:
        for predicate in (RDFS.label, RDFS.comment):
            for literal in graph.objects(resource, predicate):
                add_candidate_from_literal(
                    str(literal),
                    resource=resource,
                    predicate=predicate,
                    source=source,
                    source_priority=source_priority,
                )

    # ---------------------------------------------------------
    # Factoid selbst:
    # höchste Priorität, weil dessen Text direkt beschreibt,
    # welche Aussage aus der Quelle extrahiert wurde.
    # ---------------------------------------------------------

    inspect_resource(
        factoid_uri,
        source="factoid",
        source_priority=2,
    )

    # ---------------------------------------------------------
    # Asserted Event / State:
    # ebenfalls relevant, aber sekundär.
    # ---------------------------------------------------------

    for predicate in (
        RG.assertsEvent,
        RG.assertsState,
    ):
        for target in graph.objects(factoid_uri, predicate):
            if isinstance(target, URIRef):
                inspect_resource(
                    target,
                    source=str(predicate),
                    source_priority=1,
                )

    # Doppelte Werte zusammenfassen.
    # Bei gleichem value den Kandidaten mit höherer
    # Quellpriorität behalten.
    unique: dict[str, dict[str, Any]] = {}

    for candidate in candidates:
        value = candidate["value"]

        existing = unique.get(value)

        if existing is None:
            unique[value] = candidate
            continue

        if candidate["source_priority"] > existing["source_priority"]:
            unique[value] = candidate

    result = list(unique.values())

    # Wichtig:
    #   1. Anzahl der Quelltokens
    #   2. Nähe zum Factoid
    #   3. Zeichenlänge
    result.sort(
        key=lambda item: (
            item["token_count"],
            item["source_priority"],
            len(item["value"]),
        ),
        reverse=True,
    )

    return result

def extract_factoid_provenance_ttl(
    input_ttl: str,
    *,
    username: str,
    user_id: str,
    software_hash: str,
    software_version: str,
    ontology_uri: str,
    ontology_label: str = "Repertorium Germanicum Ontology",
    started_at: str,
    ended_at: str,
    regest_id: str,
) -> str:
    """
    Reads a string in Turtle format, extracts all rg:Factoid instances contained within it,
    and generates a PROV-O Turtle string from them.

    Parameters:
    - input_ttl: str - The input Turtle string containing rg:Factoid instances.
    - username: str - The name of the user who ran the workflow.
    - user_id: str - The ID of the user who ran the workflow.
    - software_hash: str - The hash of the software used in the workflow.
    - software_version: str - The version of the software used in the workflow.
    - ontology_uri: str - The URI of the ontology used in the workflow.
    - ontology_label: str - The label of the ontology used in the workflow (default: "Repertorium Germanicum Ontology").
    - started_at: str - The start time of the workflow in ISO 8601 format.
    - ended_at: str - The end time of the workflow in ISO 8601 format.
    - regest_id: str - The ID of the regesta used in the workflow.

    Output:
    str in ttl format containing the provenance information of the factoid extraction process.
    """
    source_graph = Graph()
    source_graph.parse(data=input_ttl, format="turtle")

    # Entities
    source_ttl = sorted(
        source_graph.subjects(RDF.type, RG.CurialUnitOfTransmission),
        key=lambda uri: str(uri),
    )

    source = source_ttl[0]

    entity_graph = Graph()
    entity_graph.bind("rgi", RGI)
    entity_graph.bind("prov", PROV)

    entity_graph.add((source, RDF.type, PROV.Entity))
    entity_graph.add((source, RDFS.label, Literal(f"{source.split('/')[-1]} (source regesta)", lang="en")))

    entity_graph.add((URIRef(ontology_uri), RDF.type, PROV.Entity))
    entity_graph.add((URIRef(ontology_uri), RDFS.label, Literal(ontology_label, lang="en")))

    entity_prefixes, entities = _seperate_prefixes_entities(entity_graph)
    
    # Agents
    agent_graph = Graph()
    agent_graph.bind("rgi", RGI)
    agent_graph.bind("prov", PROV)
    
    agent_graph.add((RGI[user_id], RDF.type, PROV.Person))
    agent_graph.add((RGI[user_id], RDFS.label, Literal(username, lang="en")))

    software_agent_uri = URIRef(f"https://datamodel.hisqu.de/agent#dmw-{software_hash}-{user_id}")

    agent_graph.add((software_agent_uri, RDF.type, PROV.SoftwareAgent))
    agent_graph.add((software_agent_uri, RDFS.label, Literal(f"Datamodel Workflow {software_version}", lang="en")))
    agent_graph.add((software_agent_uri, PROV.actedOnBehalfOf, RGI[user_id]))

    agent_prefixes, agents = _seperate_prefixes_entities(agent_graph)

    # Activities
    activity_graph = Graph()
    activity_graph.bind("rgi", RGI)
    activity_graph.bind("prov", PROV)

    activity_uri = RGI[f"Activity_FactoidExtraction_{regest_id}_run_1"]
    regesta_uri = RGI[f"Regesta_{regest_id}"]

    activity_graph.add((activity_uri, RDF.type, PROV.Activity))
    activity_graph.add((activity_uri, RDFS.label, Literal(f"Modelling of factoids from regesta using Ontology {ontology_uri.rstrip('/').split('/')[-1]} and Datamodel Workflow (hash {software_hash})", lang="en")))
    activity_graph.add((activity_uri, PROV.startedAtTime, Literal(started_at, datatype=XSD.dateTime)))
    activity_graph.add((activity_uri, PROV.endedAtTime, Literal(ended_at, datatype=XSD.dateTime)))
    activity_graph.add((activity_uri, PROV.wasAssociatedWith, software_agent_uri))
    activity_graph.add((activity_uri, PROV.wasAssociatedWith, RGI[user_id]))
    activity_graph.add((activity_uri, PROV.used, regesta_uri))
    activity_graph.add((activity_uri, PROV.used, URIRef(ontology_uri)))
    
    activity_prefixes, activities = _seperate_prefixes_entities(activity_graph)

    # Factoids
    factoid_graph = Graph()
    factoid_graph.bind("rgi", RGI)
    factoid_graph.bind("prov", PROV)
    factoid_graph.bind("oa", OA)
    
    factoids_ttl = sorted(
        source_graph.subjects(RDF.type, RG.Factoid),
        key=lambda uri: str(uri),
    )
    regest_literal = source_graph.value(
        subject=regesta_uri,
        predicate=RDFS.label,
    )
    regest_text = str(regest_literal)

    for factoid_uri in factoids_ttl:
        factoid_graph.add((factoid_uri, RDF.type, PROV.Entity))
        factoid_graph.add((factoid_uri, PROV.wasGeneratedBy, activity_uri))
        factoid_graph.add((factoid_uri, PROV.wasDerivedFrom, regesta_uri))

        candidates = _collect_factoid_annotation_candidates(
            source_graph,
            factoid_uri,
            regest_text,
        )

        if not candidates:
            raise ValueError(f"No candidates found for factoid {factoid_uri}")

        span_result = infer_annotation_spans(regest_text, candidates)

        if span_result.spanned == []:
                    raise ValueError(f"No spanned candidates found for factoid {factoid_uri}")

        best_span = max(span_result.spanned, key=lambda item: (item.get("token_count", 0), item.get("source_priority", 0), item["end"] - item["start"]),)

        factoid_graph.add(
            (
                factoid_uri,
                SCHEMA.text,
                Literal(best_span["value"], lang="en"),
            )
        )

        selector_node = BNode()  # Anonymer Knoten für den Selector
        factoid_graph.add((factoid_uri, OA.hasSelector, selector_node))
        factoid_graph.add((selector_node, RDF.type, OA.TextPositionSelector))
        factoid_graph.add((selector_node, OA.start, Literal(best_span["start"])))
        factoid_graph.add( (selector_node, OA.end, Literal(best_span["end"])))

    
    factoid_prefixes, factoids = _seperate_prefixes_entities(factoid_graph)

    return str(
        title_card
        + _generate_prefix_string(
            entity_prefixes + agent_prefixes + activity_prefixes + factoid_prefixes
        )
        + entities_card
        + entities
        + agents_card
        + agents
        + activities_card
        + activities
        + factoids_card
        + factoids
    )

if __name__ == "__main__":
    with open("DMW-Output.ttl", "r", encoding="utf-8") as file:
        input_ttl = file.read()

    prov_ttl = extract_factoid_provenance_ttl(
        input_ttl,
        username="Daniel Motz",
        user_id="User_Daniel_Motz",
        software_hash="4e21a17",
        software_version="v0.1.0",
        ontology_uri="https://hisqu.de/ontology/0.1.0",
        started_at="2026-06-22T00:00:00Z",
        ended_at="2026-06-22T00:10:00Z",
        regest_id="1_377"
    )
    
    print(prov_ttl)