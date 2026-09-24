"""Measure context selection with a deterministic synthetic ontology and query."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import OWL, RDF, RDFS, SKOS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from datamodel_workflow.knowledge import (  # noqa: E402
    KnowledgeConfig,
    ModuleOwnership,
    build_index,
    select_context,
)

EX = Namespace("https://example.test/benchmark#")
CASES = (
    ("reviewed annotation", (str(EX.Annotation), str(EX.Review))),
    ("text source", (str(EX.Document), str(EX.Source))),
    ("review status", (str(EX.Review), str(EX.Status))),
    ("document note", (str(EX.Document), str(EX.Note))),
)


def _count(text: str) -> int:
    return len(text.split())


def _fixture() -> tuple[Graph, KnowledgeConfig]:
    graph = Graph()
    entries = (
        (EX.Annotation, "Annotation", "A reviewed annotation on text"),
        (EX.Review, "Review", "A human review of an annotation"),
        (EX.Document, "Document", "A source text document"),
        (EX.Source, "Source", "The origin of a document"),
        (EX.Status, "Status", "Review status"),
        (EX.Note, "Note", "A short document note"),
    )
    for iri, label, definition in entries:
        graph.add((iri, RDF.type, OWL.Class))
        graph.add((iri, RDFS.label, Literal(label)))
        graph.add((iri, SKOS.definition, Literal(definition)))
    graph.add((EX.Annotation, RDFS.subClassOf, EX.Review))
    graph.add((EX.Document, RDFS.subClassOf, EX.Source))
    graph.add((EX.Review, RDFS.subClassOf, EX.Status))
    graph.add((EX.Document, RDFS.subClassOf, EX.Note))
    config = KnowledgeConfig(
        modules=(
            ModuleOwnership(
                module_id="synthetic",
                ontology_iri=str(EX),
                repository="example/fixture",
                path="fixture.ttl",
                owned_namespaces=(str(EX),),
            ),
        )
    )
    return graph, config


def _ndcg(ranked: tuple[str, ...], relevant: tuple[str, ...], cutoff: int) -> float:
    gains = sum(
        1 / math.log2(position + 2)
        for position, iri in enumerate(ranked[:cutoff])
        if iri in relevant
    )
    ideal = sum(
        1 / math.log2(position + 2) for position in range(min(len(relevant), cutoff))
    )
    return gains / ideal if ideal else 0.0


def benchmark() -> dict[str, Any]:
    cutoff = 5
    graph, config = _fixture()
    triples = sorted((str(s), str(p), str(o)) for s, p, o in graph)
    fixture_sha = hashlib.sha256(
        json.dumps(
            triples,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()
    index = build_index({"synthetic": graph}, config=config, closure_sha256=fixture_sha)
    rows: list[dict[str, Any]] = []
    for query, relevant in CASES:
        full = select_context(
            index,
            query,
            mode="full",
            token_budget=10000,
            token_counter=_count,
        )
        ranked = select_context(
            index,
            query,
            mode="ranked",
            token_budget=45,
            token_counter=_count,
            full_detail_limit=2,
        )
        selected = tuple(item.term.iri for item in ranked.terms)
        top = selected[:cutoff]
        rows.append(
            {
                "query": query,
                "gold_iris": relevant,
                "ranked_iris": selected,
                "recall_at_5": len(set(top) & set(relevant)) / len(relevant),
                "ndcg_at_5": _ndcg(top, relevant, cutoff),
                "full_detail_coverage": len(
                    {item.term.iri for item in ranked.terms if item.tier == "full"}
                    & set(relevant)
                )
                / len(relevant),
                "ranked_tokens": ranked.token_count,
                "full_tokens": full.token_count,
                "size_ratio": ranked.token_count / full.token_count,
                "context": ranked.text,
            }
        )
    return {
        "fixture_kind": "synthetic_not_domain_gold",
        "cutoff": cutoff,
        "fixture_sha256": fixture_sha,
        "index_sha256": index.identity_sha256,
        "queries": rows,
        "mean_recall_at_5": sum(row["recall_at_5"] for row in rows) / len(rows),
        "mean_ndcg_at_5": sum(row["ndcg_at_5"] for row in rows) / len(rows),
        "mean_full_detail_coverage": sum(row["full_detail_coverage"] for row in rows)
        / len(rows),
        "mean_size_ratio": sum(row["size_ratio"] for row in rows) / len(rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()
    result = benchmark()
    for row in result["queries"]:
        print(
            f"\n### {row['query']} ({row['ranked_tokens']}/{row['full_tokens']} tokens)"
        )
        print(row["context"])
    if args.json_out:
        args.json_out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        "\n"
        + json.dumps(
            {key: value for key, value in result.items() if key != "queries"},
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
