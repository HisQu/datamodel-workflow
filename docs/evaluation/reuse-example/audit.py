"""Validate a process graph with the DMW process shapes and ask it the audit questions, with
rdflib, pySHACL and owlrl (installed with pySHACL) alone; no DMW code.

    python audit.py harbour.ttl --ontology process.ttl --shapes process-shapes.ttl \
        --queries queries --questions <the release's queries folder>

Each query in `--queries` runs on the graph's OWL 2 RL closure with the ontology; a query
`NAME.paths.rq` beside `NAME.rq` runs on the graph as written, with no reasoner and no
ontology, and must give the same answer. Each question in `--questions` (`.rq`, or the
repository's `.json` question items) runs on the closure.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import owlrl  # type: ignore[import-untyped]
from pyshacl import validate
from rdflib import Graph, Namespace

SH = Namespace("http://www.w3.org/ns/shacl#")

Row = tuple[str | None, ...]


def load(*paths: Path) -> Graph:
    graph = Graph()
    for path in paths:
        graph.parse(path)
    return graph


def shape_results(data: Graph, ontology: Graph, shapes: Graph) -> set[tuple[str, str, str]]:
    """Each result as (severity, focus node, message), on the OWL 2 RL closure as DMW checks."""
    _, report, _ = validate(
        data, shacl_graph=shapes, ont_graph=ontology, inference="owlrl", allow_warnings=True
    )
    return {
        (
            str(report.value(result, SH.resultSeverity)).rsplit("#", 1)[1],
            str(report.value(result, SH.focusNode)),
            str(report.value(result, SH.resultMessage)),
        )
        for result in report.subjects(SH.resultSeverity, None)
    }


def closure(data: Graph, ontology: Graph) -> Graph:
    graph = Graph()
    for triple in (*data, *ontology):
        graph.add(triple)
    owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(graph)
    return graph


def answers(graph: Graph, query: str) -> set[Row]:
    """A SELECT query's rows, each value as text (None where unbound); an ASK query's one
    answer as a one-value row."""
    result = graph.query(query)
    if result.type == "ASK":
        return {(str(result.askAnswer).lower(),)}
    return {
        tuple(None if value is None else str(value) for value in row)  # type: ignore[union-attr]
        for row in result
    }


def queries(folder: Path) -> dict[str, str]:
    """Each query of a folder by its file name without suffix: `.rq` files, and the SPARQL of
    the repository's question items (`.json`)."""
    found = {path.name.removesuffix(".rq"): path.read_text("utf-8") for path in folder.glob("*.rq")}
    for path in folder.glob("*.json"):
        found[path.stem] = json.loads(path.read_text("utf-8"))["sparql"]
    return dict(sorted(found.items()))


def _print(title: str, rows: set[Row]) -> None:
    print(f"\n{title}: {len(rows)} row(s)")
    for row in sorted(rows, key=lambda row: [value or "" for value in row]):
        print("  " + " | ".join(value or "-" for value in row))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("graph", type=Path)
    parser.add_argument("--ontology", type=Path, required=True)
    parser.add_argument("--shapes", type=Path, nargs="+", required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--questions", type=Path)
    arguments = parser.parse_args()
    data, ontology, shapes = (
        load(arguments.graph),
        load(arguments.ontology),
        load(*arguments.shapes),
    )
    started = time.perf_counter()
    results = shape_results(data, ontology, shapes)
    print(f"Shapes ({time.perf_counter() - started:.1f} s): {len(results)} result(s)")
    for severity, focus, message in sorted(results):
        print(f"  {severity} {focus}\n    {message}")
    started = time.perf_counter()
    reasoned = closure(data, ontology)
    print(f"\nOWL 2 RL closure: {len(reasoned)} triples ({time.perf_counter() - started:.1f} s)")
    own = queries(arguments.queries)
    for name, query in own.items():
        if name.endswith(".paths"):
            continue
        rows = answers(reasoned, query)
        _print(name, rows)
        if f"{name}.paths" in own:
            same = answers(data, own[f"{name}.paths"]) == rows
            print(f"  without a reasoner ({name}.paths): {'the same' if same else 'DIFFERENT'}")
    if arguments.questions:
        for name, query in queries(arguments.questions).items():
            _print(f"published question {name}", answers(reasoned, query))


if __name__ == "__main__":
    main()
