"""Bounded pySHACL validation on supplied graphs only."""

from __future__ import annotations

from multiprocessing.connection import Connection
from typing import cast

from rdflib import Graph
from rdflib.namespace import SH

from .bounded import disable_network, run_bounded
from .models import SectionResult, ValidationPolicy


def _worker(connection: Connection, data: str, tbox: str, shapes: str) -> None:
    try:
        disable_network()
        from pyshacl import validate

        shape_graph = Graph().parse(data=shapes, format="nt")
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

        conforms, _, report = validate(
            Graph().parse(data=data, format="nt"),
            shacl_graph=shape_graph,
            ont_graph=Graph().parse(data=tbox, format="nt"),
            inference="none",
            advanced=False,
            do_owl_imports=False,
            meta_shacl=True,
            abort_on_first=False,
        )
        connection.send((bool(conforms), str(report)[:10_000]))
    except Exception as exc:
        connection.send((False, f"{type(exc).__name__}: {exc}"))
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

    try:
        conforms, detail = cast(
            tuple[bool, str],
            run_bounded(
                _worker,
                (
                    abox.serialize(format="nt"),
                    tbox.serialize(format="nt"),
                    shapes.serialize(format="nt"),
                ),
                seconds=policy.max_seconds,
                label="SHACL",
            ),
        )
    except (TimeoutError, ValueError, OSError) as exc:
        failed = SectionResult("failed", str(exc))
        return failed, SectionResult("skipped", "SHACL syntax check did not complete")
    if detail.startswith(("ValueError:", "ReportableRuntimeError:", "ShapeLoadError:")):
        failed = SectionResult("failed", detail)
        return failed, SectionResult("skipped", "invalid SHACL graph")
    return SectionResult(
        "passed", "SHACL graph parsed and meta-validated"
    ), SectionResult(
        "passed" if conforms else "failed",
        detail,
    )
