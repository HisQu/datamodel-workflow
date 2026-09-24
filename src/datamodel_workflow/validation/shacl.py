"""Bounded pySHACL validation on supplied graphs only."""

from __future__ import annotations

from multiprocessing.connection import Connection
from typing import cast

from rdflib import Graph, URIRef
from rdflib.namespace import RDFS, SH

from .bounded import disable_network, run_bounded
from .models import SectionResult, ValidationPolicy


def _worker(connection: Connection, data: str, subclasses: str, shapes: str) -> None:
    try:
        disable_network()
        from pyshacl import validate
        from pyshacl.errors import ValidationFailure

        shape_graph = Graph().parse(data=shapes, format="nt")
        if any(shape_graph.triples((None, SH.entailment, None))):
            raise ValueError(
                "sh:entailment is unsupported by the asserted-data profile"
            )
        if any(
            any(shape_graph.triples((None, predicate, None)))
            for predicate in (
                SH.sparql,
                SH["select"],
                SH["ask"],
                SH["construct"],
                SH.js,
            )
        ):
            raise ValueError("SHACL-SPARQL and SHACL-JS are not supported offline")
        if any(
            any(shape_graph.triples((None, predicate, None)))
            for predicate in (SH.target, SH.rule, SH.expression)
        ):
            raise ValueError("SHACL-AF targets, rules and expressions are unsupported")

        data_graph = Graph().parse(data=data, format="nt")
        data_graph += Graph().parse(data=subclasses, format="nt")
        conforms, result, report = validate(
            data_graph,
            shacl_graph=shape_graph,
            inference="none",
            advanced=False,
            do_owl_imports=False,
            meta_shacl=True,
            abort_on_first=False,
        )
        if isinstance(result, ValidationFailure):
            connection.send(("error", "ValidationFailure", str(result)[:10_000]))
            return
        connection.send(("ok", bool(conforms), str(report)[:10_000]))
    except Exception as exc:  # noqa: BLE001 - return worker errors as typed results
        connection.send(("error", type(exc).__name__, str(exc)[:10_000]))
    finally:
        connection.close()


def check_shacl(
    abox: Graph,
    tbox: Graph,
    shapes: Graph | None,
    policy: ValidationPolicy,
) -> tuple[SectionResult, SectionResult]:
    if shapes is None:
        missing = SectionResult(
            "failed" if policy.require_shapes or policy.require_reviewed else "skipped",
            "no SHACL graph supplied",
        )
        return missing, missing

    # pySHACL inoculates its data graph from ont_graph even with inference="none".
    # Project only explicit named-class links so targetClass and sh:class retain
    # subclass matching without importing ontology-side instance assertions.
    subclasses = Graph()
    for child, parent in tbox.subject_objects(RDFS.subClassOf):
        if isinstance(child, URIRef) and isinstance(parent, URIRef):
            subclasses.add((child, RDFS.subClassOf, parent))
    try:
        status, outcome, detail = cast(
            tuple[str, bool | str, str],
            run_bounded(
                _worker,
                (
                    abox.serialize(format="nt"),
                    subclasses.serialize(format="nt"),
                    shapes.serialize(format="nt"),
                ),
                seconds=policy.max_seconds,
                label="SHACL",
            ),
        )
    except (TimeoutError, ValueError, OSError) as exc:
        failed = SectionResult("failed", str(exc))
        return failed, SectionResult("skipped", "SHACL syntax check did not complete")
    if status == "error":
        failed = SectionResult("failed", f"{outcome}: {detail}")
        return failed, SectionResult("skipped", "SHACL validation did not complete")
    return SectionResult(
        "passed", "SHACL graph parsed and meta-validated"
    ), SectionResult(
        "passed" if outcome else "failed",
        detail,
    )
