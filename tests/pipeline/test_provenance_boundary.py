"""Recorded RDF evidence projection retains the production sandbox boundary."""

import pytest
from rdflib.namespace import RDF

from datamodel_workflow.datamodel.design import proposals
from datamodel_workflow.datamodel.design.proposals import validate_assertion_evidence
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.provenance import assertion_evidence
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.support.pipeline_recording import completed_run


@pytest.mark.asyncio
async def test_provenance_checks_evidence_in_existing_sandbox_with_frozen_policy(
    monkeypatch,
):
    frozen, checkpoints = await completed_run()
    direct = set(
        build_provenance(frozen, checkpoints, REGISTRY, bounded_executor=run_bounded)
    )
    calls = []

    def bounded(function, args, *, seconds, label, kwargs=None):
        calls.append((function, seconds, kwargs))
        return run_bounded(function, args, seconds=seconds, label=label, kwargs=kwargs)

    def forbidden(*args, **kwargs):
        raise AssertionError("application process must not parse evidence RDF")

    monkeypatch.setattr(proposals, "_abox_graph", forbidden)
    graph = build_provenance(frozen, checkpoints, REGISTRY, bounded_executor=bounded)
    assert set(graph) == direct
    assert list(graph.subjects(RDF.type, assertion_evidence.OA.Annotation))
    assert calls
    assert all(function is validate_assertion_evidence for function, _, _ in calls)
    model_step = next(step for step in frozen.steps if step.kind == "model")
    policy = model_step.context["ontology"]["base"]["policy"]
    assert calls[-1][1] == policy["max_seconds"]
    assert calls[-1][2]["max_triples"] == policy["max_triples"]


@pytest.mark.asyncio
async def test_provenance_does_not_fall_back_to_direct_parse_after_sandbox_timeout(
    monkeypatch,
):
    frozen, checkpoints = await completed_run()

    def deadline(*args, **kwargs):
        raise TimeoutError("bounded evidence deadline")

    def forbidden(*args, **kwargs):
        raise AssertionError("unbounded fallback")

    monkeypatch.setattr(proposals, "_abox_graph", forbidden)
    with pytest.raises(TimeoutError, match="bounded evidence deadline"):
        build_provenance(frozen, checkpoints, REGISTRY, bounded_executor=deadline)
