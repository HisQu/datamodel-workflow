import asyncio

import pytest

import ner.scripts.ner_pipeline as ner_pipeline_module
from src.datamodel_workflow.routes import ner as ner_routes
from ner.scripts.ner_pipeline import PipelineResult


@pytest.mark.asyncio
async def test_ner_pipeline_close_hooks_are_guarded():
    ner_routes._install_ner_pipeline_mongo_close_guard()

    assert (
        ner_pipeline_module.RG_raw.close_mongo_client
        is ner_routes._noop_mongo_close_for_ner_pipeline
    )
    assert (
        ner_pipeline_module.annotated.close_mongo_client
        is ner_routes._noop_mongo_close_for_ner_pipeline
    )

    await ner_pipeline_module.RG_raw.close_mongo_client()
    await ner_pipeline_module.annotated.close_mongo_client()


@pytest.mark.asyncio
async def test_run_ner_pipeline_isolated_uses_current_event_loop(monkeypatch):
    current_loop_id = id(asyncio.get_running_loop())
    seen_loop_id = {"value": None}

    async def _fake_run_ner_pipeline(**_kwargs):
        seen_loop_id["value"] = id(asyncio.get_running_loop())
        return PipelineResult(success=True, message="ok")

    monkeypatch.setattr(ner_routes, "run_ner_pipeline", _fake_run_ner_pipeline)

    result = await ner_routes._run_ner_pipeline_isolated(model="x")

    assert result.success is True
    assert seen_loop_id["value"] == current_loop_id
