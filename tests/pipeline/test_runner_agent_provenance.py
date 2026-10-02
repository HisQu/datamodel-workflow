"""Local call delegation uses delivery-recorded Connect identity."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

import json

import pytest
from rdflib.namespace import PROV

from datamodel_workflow.core.completion import RunnerFacts
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.support.pipeline_recording import agents, completed_run, with_calls


@pytest.mark.asyncio
@pytest.mark.parametrize("version", [None, "0.9.3"])
async def test_local_model_delegates_through_its_recorded_runner(version):
    prepared, checkpoints = await completed_run()
    runner = RunnerFacts(device_id="recorded-device", connect_version=version)
    local = with_calls(checkpoints, connection_mode="local", runner=runner)
    graph = build_provenance(prepared, local, REGISTRY, bounded_executor=run_bounded)
    labels = agents(graph)
    connect = next(
        agent for label, agent in labels.items() if label.startswith("DMW Connect ")
    )
    dmw = next(
        agent for label, agent in labels.items() if label.startswith("DMW 1.1.0")
    )
    model = next(agent for label, agent in labels.items() if label.startswith("test "))
    assert f"DMW Connect {version or 'unknown version'} (recorded-device)" in labels
    for delegation in graph.objects(model, PROV.qualifiedDelegation):
        action = graph.value(delegation, PROV.hadActivity)
        assert graph.value(delegation, PROV.agent) == connect
        assert (action, PROV.wasAssociatedWith, connect) in graph
        assert any(
            graph.value(node, PROV.agent) == dmw
            and graph.value(node, PROV.hadActivity) == action
            for node in graph.objects(connect, PROV.qualifiedDelegation)
        )
    assert not list(graph.triples((None, PROV.actedOnBehalfOf, None)))


@pytest.mark.asyncio
async def test_runner_identity_uses_only_frozen_version_and_device(monkeypatch):
    prepared, checkpoints = await completed_run()
    runner = RunnerFacts(device_id="recorded-device", connect_version="0.9.3")
    recorded = with_calls(checkpoints, connection_mode="local", runner=runner)
    original = build_provenance(
        prepared, recorded, REGISTRY, bounded_executor=run_bounded
    )
    monkeypatch.setenv("DMW_CONNECT_VERSION", "future-version")
    assert set(
        build_provenance(prepared, recorded, REGISTRY, bounded_executor=run_bounded)
    ) == set(original)
    for field, value in (("device_id", "another-device"), ("connect_version", "0.9.4")):
        changed = with_calls(recorded, runner=runner.model_copy(update={field: value}))
        assert set(
            agents(
                build_provenance(
                    prepared, changed, REGISTRY, bounded_executor=run_bounded
                )
            ).values()
        ) != set(agents(original).values())
    without_runner = with_calls(recorded, runner=None)
    assert not any(
        label.startswith("DMW Connect ")
        for label in agents(
            build_provenance(
                prepared, without_runner, REGISTRY, bounded_executor=run_bounded
            )
        )
    )
    # Schema versions belong to each saved call, rather than the export environment.
    assert all(call.identity_schema == 1 for item in recorded for call in item.calls)
    assert all(
        json.loads(item.model_dump_json())["software"]["identity_schema"] == 1
        for item in recorded
    )
