"""Reproduce a local six-source WP7 experiment, never a closure activation."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from gta.completion import Message, estimate_tokens
from rdflib import Graph
from rdflib.namespace import OWL, RDF, RDFS, SKOS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from datamodel_workflow.knowledge import (  # noqa: E402
    KnowledgeConfig,
    ModuleOwnership,
    build_index,
    select_context,
)

COMMIT = "ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4"
MODULES = (
    ("fco", "https://hisqu.de/fco#"),
    ("fco_extraction", "https://hisqu.de/fcx#"),
    ("rgo_core", "https://hisqu.de/rgo#"),
    ("rgo_bibliography", "https://hisqu.de/ontology#"),
    ("rgo_events", "https://hisqu.de/ontology#"),
    ("rgo_geo", "https://hisqu.de/ontology#"),
)


def inspect(repo: Path, commit: str = COMMIT) -> dict[str, Any]:
    """Use only `git show` at the pinned local checkout; no remote reads."""
    graphs: dict[str, Graph] = {}
    owners: list[ModuleOwnership] = []
    sources: list[dict[str, Any]] = []
    unresolved: list[str] = []
    for module_id, namespace in MODULES:
        path = f"src/ontology/{module_id}.ttl"
        content = subprocess.check_output(
            ["git", "-C", str(repo), "show", f"{commit}:{path}"],
        )
        # The fallback is only a Turtle base for files without owl:Ontology;
        # it does not assert an ontology identity or configure WP4 imports.
        graph = Graph().parse(
            data=content.decode("utf-8"), format="turtle", publicID=namespace
        )
        declared = sorted(str(iri) for iri in graph.subjects(RDF.type, OWL.Ontology))
        if not declared:
            unresolved.append(module_id)
        graphs[module_id] = graph
        owners.append(
            ModuleOwnership(
                module_id=module_id,
                ontology_iri=declared[0] if declared else namespace,
                repository="HisQu/Ontology-Development",
                path=path,
                owned_namespaces=(namespace,),
            )
        )
        sources.append(
            {
                "module_id": module_id,
                "path": path,
                "sha256": hashlib.sha256(content).hexdigest(),
                "triples": len(graph),
                "declared_ontology_iris": declared,
            }
        )
    identity_input = json.dumps(
        {"commit": commit, "source_sha256": [row["sha256"] for row in sources]},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    config = KnowledgeConfig(
        modules=tuple(owners),
        definition_predicates=(str(SKOS.definition), str(RDFS.comment)),
    )
    index = build_index(
        graphs,
        config=config,
        closure_sha256=hashlib.sha256(identity_input).hexdigest(),
    )
    context = select_context(
        index,
        "",
        mode="full",
        token_budget=1_000_000,
        token_counter=lambda value: (
            estimate_tokens((Message(role="user", content=value),)).tokens
        ),
    )
    return {
        "kind": "local_technical_experiment_not_wp4_closure",
        "commit": commit,
        "sources": sources,
        "unresolved_ontology_identity_modules": unresolved,
        "technical_input_sha256": hashlib.sha256(identity_input).hexdigest(),
        "indexed_terms": len(index.terms),
        "owned_terms": sum(term.owned for term in index.terms.values()),
        "owned_definitions": sum(
            bool(term.definition) for term in index.terms.values() if term.owned
        ),
        "relations": sum(len(edges) for edges in index.relations.values()),
        "full_context_estimated_tokens": context.token_count,
        "full_context_utf8_bytes": len(context.text.encode("utf-8")),
        "index_sha256": index.identity_sha256,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo",
        type=Path,
        default=(Path(__file__).resolve().parents[2] / "Ontology-Development"),
    )
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()
    result = inspect(args.repo)
    rendered = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
    if args.json_out:
        args.json_out.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
