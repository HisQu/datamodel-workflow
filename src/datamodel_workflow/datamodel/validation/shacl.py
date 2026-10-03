"""Bounded pySHACL validation on supplied graphs only."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from rdflib import Graph, Literal
from rdflib.namespace import SH
from rdflib.term import Node


from datamodel_workflow.datamodel.validation.graph_policy import named_subclass_links
from datamodel_workflow.datamodel.validation.models import (
    SectionResult,
    ValidationPolicy,
)


def _validate_shape_metadata(shapes: str) -> None:
    """Check SHACL-SHACL independently of a store's shape compilation flag."""
    from pyshacl.entrypoints import meta_validate
    from pyshacl.errors import ReportableRuntimeError, ValidationFailure

    graph = Graph().parse(data=shapes, format="nt")
    try:
        conforms, result, report = meta_validate(
            graph, inference="none", do_owl_imports=False, advanced=False
        )
    except ReportableRuntimeError as error:
        raise ValueError(f"invalid SHACL graph: {str(error)[:10_000]}") from error
    if isinstance(result, ValidationFailure) or not conforms:
        raise ValueError(f"invalid SHACL graph: {str(report)[:10_000]}")


def _validate_shacl_graphs(
    data: str, subclasses: str, shapes: str
) -> tuple[bool, str, bool]:
    from pyshacl import validate
    from pyshacl.errors import ReportableRuntimeError, ValidationFailure

    shape_graph = Graph().parse(data=shapes, format="nt")
    if any(shape_graph.triples((None, SH.entailment, None))):
        raise ValueError("sh:entailment is unsupported by the asserted-data profile")
    if any(
        any(shape_graph.triples((None, predicate, None)))
        for predicate in (SH.sparql, SH["select"], SH["ask"], SH["construct"], SH.js)
    ):
        raise ValueError("SHACL-SPARQL and SHACL-JS are not supported offline")
    if any(
        any(shape_graph.triples((None, predicate, None)))
        for predicate in (SH.target, SH.rule, SH.expression)
    ):
        raise ValueError("SHACL-AF targets, rules and expressions are unsupported")

    data_graph = Graph().parse(data=data, format="nt")
    data_graph += Graph().parse(data=subclasses, format="nt")
    try:
        conforms, result, report = validate(
            data_graph,
            shacl_graph=shape_graph,
            inference="none",
            advanced=False,
            do_owl_imports=False,
            meta_shacl=True,
            abort_on_first=False,
        )
    except ReportableRuntimeError as error:
        raise ValueError(f"invalid SHACL graph: {str(error)[:10_000]}") from error
    if isinstance(result, ValidationFailure):
        raise ValueError(f"ValidationFailure: {str(result)[:10_000]}")
    return (
        bool(conforms),
        str(report)[:10_000],
        _has_applicable_constraints(
            data_graph,
            shape_graph,
        ),
    )


def check_shacl_evaluation(
    abox: Graph,
    tbox: Graph,
    shapes: Graph | None,
    policy: ValidationPolicy,
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[SectionResult, SectionResult, bool]:
    if shapes is None:
        missing = SectionResult(
            "failed" if policy.require_shapes or policy.require_reviewed else "skipped",
            "no SHACL graph supplied",
        )
        return missing, missing, False

    # pySHACL inoculates its data graph from ont_graph even with inference="none".
    # Project only explicit named-class links so targetClass and sh:class retain
    # subclass matching without importing ontology-side instance assertions.
    subclasses = named_subclass_links(tbox)
    try:
        outcome, detail, applicable = bounded_executor(
            _validate_shacl_graphs,
            (
                abox.serialize(format="nt"),
                subclasses.serialize(format="nt"),
                shapes.serialize(format="nt"),
            ),
            seconds=policy.max_seconds,
            label="SHACL",
        )
    except (TimeoutError, OSError) as exc:
        failed = SectionResult("failed", str(exc))
        return (
            failed,
            SectionResult("skipped", "SHACL syntax check did not complete"),
            False,
        )
    except ValueError as exc:
        failed = SectionResult("failed", str(exc))
        return (
            failed,
            SectionResult("skipped", "SHACL validation did not complete"),
            False,
        )
    return (
        SectionResult("passed", "SHACL graph parsed and meta-validated"),
        SectionResult(
            "passed" if outcome else "failed",
            detail,
        ),
        applicable,
    )


def check_shacl(
    abox: Graph,
    tbox: Graph,
    shapes: Graph | None,
    policy: ValidationPolicy,
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[SectionResult, SectionResult]:
    syntax, conformance, _ = check_shacl_evaluation(
        abox, tbox, shapes, policy, bounded_executor=bounded_executor
    )
    return syntax, conformance


def _has_applicable_constraints(data_graph: Graph, shape_graph: Graph) -> bool:
    """Use pySHACL's own target and constraint definitions for a non-vacuous pass."""
    from pyshacl.constraints import ALL_CONSTRAINT_PARAMETERS
    from pyshacl.shapes_graph import ShapesGraph

    known = frozenset(ALL_CONSTRAINT_PARAMETERS)
    nested = {SH.property, SH.node, SH["not"], SH.qualifiedValueShape}
    listed = {SH["and"], SH["or"], SH.xone}
    auxiliary = {SH.ignoredProperties, SH.qualifiedValueShapesDisjoint}

    def constrained(node: Node, seen: frozenset[Node]) -> bool:
        if node in seen:
            return False
        deactivated = shape_graph.value(node, SH.deactivated)
        if isinstance(deactivated, Literal) and bool(deactivated.value):
            return False
        visited = seen | {node}
        for predicate, obj in shape_graph.predicate_objects(node):
            if predicate not in known or predicate in auxiliary:
                continue
            if predicate in nested:
                if constrained(obj, visited):
                    return True
            elif predicate in listed:
                if any(constrained(item, visited) for item in shape_graph.items(obj)):
                    return True
            else:
                return True
        return False

    return any(
        not shape.deactivated
        and bool(shape.focus_nodes(data_graph))
        and constrained(shape.node, frozenset())
        for shape in ShapesGraph(shape_graph).shapes
    )
