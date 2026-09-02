#!/usr/bin/env python3

import sys
from pathlib import Path
from rdflib import Graph

try:
    from owlrl import DeductiveClosure, RDFS_Semantics, OWLRL_Semantics
    OWLRL_AVAILABLE = True
except ImportError:
    OWLRL_AVAILABLE = False


def validate_ttl(path: str, reasoning: str = "rdfs") -> bool:
    ttl_path = Path(path)

    if not ttl_path.exists():
        print(f"ERROR: File not found: {ttl_path}")
        return False

    graph = Graph()

    try:
        graph.parse(ttl_path, format="turtle")
        print(f"OK: Turtle syntax is valid.")
        print(f"Loaded triples: {len(graph)}")
    except Exception as e:
        print("ERROR: Invalid Turtle/RDF syntax.")
        print(e)
        return False

    if reasoning:
        if not OWLRL_AVAILABLE:
            print(
                "WARNING: owlrl is not installed, skipping RDF/RDFS/OWL reasoning checks."
            )
            print("Install it with: pip install owlrl")
            return True

        try:
            before = len(graph)

            if reasoning == "rdfs":
                DeductiveClosure(RDFS_Semantics).expand(graph)
                print("OK: RDFS reasoning completed.")
            elif reasoning == "owlrl":
                DeductiveClosure(OWLRL_Semantics).expand(graph)
                print("OK: OWL-RL reasoning completed.")
            else:
                print(f"ERROR: Unknown reasoning mode: {reasoning}")
                return False

            after = len(graph)
            print(f"Inferred triples: {after - before}")
            print(f"Total triples after reasoning: {after}")

        except Exception as e:
            print("ERROR: Reasoning failed.")
            print(e)
            return False

    return True


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python validate_ontology.py ontology.ttl [rdfs|owlrl|none]")
        sys.exit(1)

    ontology_file = sys.argv[1]
    reasoning_mode = sys.argv[2] if len(sys.argv) > 2 else "rdfs"

    if reasoning_mode == "none":
        reasoning_mode = None

    success = validate_ttl(ontology_file, reasoning_mode)
    sys.exit(0 if success else 1)