"""Configured routing rejects preparation before any source/provider access."""

from __future__ import annotations
from types import SimpleNamespace
import pytest
from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.connections.models import ConnectionUnavailable
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.generation import prepare_request
from datamodel_workflow.runtime.modelling import prepare_modelling_request
from datamodel_workflow.runtime.modelling_requests import ModellingRequest
from datamodel_workflow.runtime.extraction import (
    prepare_extraction_request,
    prepare_released_extraction_request,
)
from datamodel_workflow.threads.models import ThreadScope


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "task", ["annotation", "modelling", "extraction", "released_extraction"]
)
async def test_disallowed_route_rejects_before_prepare_reads(task):
    settings = ApplicationSettings(
        project=ProjectConfig(connection_policy={"allowed_routes": ["local"]})
    )
    scope = ThreadScope(owner_id="alice", project_id="project")
    selection = CompletionSelection(
        provider="openai", model="fixture", connection_id="personal"
    )
    with pytest.raises(ConnectionUnavailable) as rejected:
        if task == "annotation":
            await prepare_request(SimpleNamespace(selection=selection), scope, settings)
        elif task == "modelling":
            await prepare_modelling_request(
                ModellingRequest(
                    document_ids=("source",),
                    intent="intent",
                    branch="main",
                    selection=selection,
                ),
                scope=scope,
                settings=settings,
            )
        elif task == "released_extraction":
            await prepare_released_extraction_request(
                settings, scope, "a" * 64, "source", "intent", selection, branch="main"
            )
        else:
            await prepare_extraction_request(
                settings, scope, None, "source", "intent", selection
            )
    assert rejected.value.code == "connection.route.not_permitted"
