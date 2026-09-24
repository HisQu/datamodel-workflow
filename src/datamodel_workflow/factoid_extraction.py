from __future__ import annotations

from rdflib import Graph, Namespace, RDF, RDFS, URIRef, Literal
from rdflib.namespace import XSD
from .annotation_spans import infer_annotation_spans

RG = Namespace("https://hisqu.de/ontology#")
XSD = Namespace("http://www.w3.org/2001/XMLSchema#")
RGI = Namespace("https://hisqu.de/data/rg-A/")
PROV = Namespace("http://www.w3.org/ns/prov#")
SCHEMA = Namespace("https://schema.org/")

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
    
    factoids_ttl = sorted(
        source_graph.subjects(RDF.type, RG.Factoid),
        key=lambda uri: str(uri),
    )

    if not factoids_ttl:
        raise ValueError("Found no rg:Factoid instances in the input Turtle data.")

    for factoid_uri in factoids_ttl:
        factoid_graph.add((factoid_uri, RDF.type, PROV.Entity))
        factoid_graph.add((factoid_uri, PROV.wasGeneratedBy, activity_uri))
        factoid_graph.add((factoid_uri, PROV.wasDerivedFrom, regesta_uri))
        regest_text = str(source_graph.value(subject=regesta_uri, predicate=RDFS.label)) or None
        if not regest_text:
            raise ValueError(f"Could not find the label (text) of the regesta {regesta_uri} in the input Turtle data.")
        
        factoid_entity = str(factoid_graph.value(subject=factoid_uri, predicate=RDFS.comment)) or None
        if not factoid_entity:
            raise ValueError(f"Could not find the label (text) of the factoid {factoid_uri} in the input Turtle data.")
        span = infer_annotation_spans(regest_text, factoid_entity)
        factoid_graph.add((factoid_uri, SCHEMA.text, Literal(span.spanned, lang="en")))

    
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