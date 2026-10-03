"""Run-local support roles reuse and freeze the existing authorized source loader."""

import asyncio
from unittest.mock import AsyncMock
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.pipeline.context import (
    ContextRequest,
    resolve_material_references,
)
from datamodel_workflow.pipeline.models import RecipeStep
from datamodel_workflow.runtime.pipeline_materials import FrozenMaterialContext
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from tests.pipeline.fixtures import SCOPE, source_document


def request(materials=None, documents=()):
    return ContextRequest(
        RecipeStep(id="annotate", kind="annotate"),
        documents,
        SCOPE,
        DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
        materials or {},
    )


def test_material_choice_omission_and_explicit_empty_selection():
    assert "materials" not in WorkflowContextChoice().model_dump(mode="json")
    assert (
        WorkflowContextChoice(materials={}).model_dump(mode="json")["materials"] == {}
    )
    for alias in ("", "a" * 121):
        with pytest.raises(ValidationError):
            WorkflowContextChoice(materials={alias: source_document().document})


def test_material_references_merge_named_roles_without_changing_exact_revisions():
    primary, support = source_document(), source_document("support")
    current = request({"recipe_background": support.document}, (primary,))
    assert resolve_material_references(
        current, SCOPE, (primary,), {"run_background": support.document}, 2
    ) == {
        "recipe_background": support.document,
        "run_background": support.document,
    }
    with pytest.raises(InvalidRequest) as failure:
        resolve_material_references(current, SCOPE, (support,), {}, 2)
    assert failure.value.code == "pipeline.material_context"


@pytest.mark.asyncio
async def test_sources_and_materials_freeze_one_exact_authorized_read(monkeypatch):
    primary, support = source_document(), source_document("support")
    loader = AsyncMock(return_value=(support,))
    monkeypatch.setattr(
        "datamodel_workflow.runtime.inputs.load_reference_materials", loader
    )
    settings = ApplicationSettings()
    context = FrozenMaterialContext(
        settings, SCOPE, (primary,), {"selected": support.document}
    )
    current = request({"configured": support.document}, (primary,))
    sources, materials = await asyncio.gather(
        context.sources(current), context.materials(current)
    )
    await context.sources(current)
    loader.assert_awaited_once_with(
        {"configured": support.document, "selected": support.document},
        (primary,),
        SCOPE,
        settings,
    )
    assert materials["documents"][0]["document"] == support.document.model_dump(
        mode="json"
    )
    assert sources["materials"][0]["document"] == support.document.model_dump(
        mode="json"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case,code",
    [
        ("alias", "pipeline.material_alias"),
        ("primary", "pipeline.material_primary_revision"),
        ("limit", "pipeline.material_limit"),
    ],
)
async def test_material_policy_rejects_conflicts_before_source_read(
    monkeypatch, case, code
):
    primary, support = source_document(), source_document("support")
    loader = AsyncMock()
    monkeypatch.setattr(
        "datamodel_workflow.runtime.inputs.load_reference_materials", loader
    )
    selection = {"selected": support.document}
    configured = {}
    settings = ApplicationSettings(workflow={"max_batch_documents": 1})
    if case == "alias":
        configured = {"selected": primary.document}
    elif case == "primary":
        selection = {
            "selected": primary.document.model_copy(update={"revision": "other"})
        }
    else:
        configured = {"configured": source_document("another").document}
    context = FrozenMaterialContext(settings, SCOPE, (primary,), selection)
    with pytest.raises(InvalidRequest) as failure:
        await context.sources(request(configured, (primary,)))
    assert failure.value.code == code
    loader.assert_not_awaited()


@pytest.mark.asyncio
async def test_authority_failure_never_becomes_empty_material_context(monkeypatch):
    denied = InvalidRequest("Read revoked", code="corpus.read_denied")
    loader = AsyncMock(side_effect=denied)
    monkeypatch.setattr(
        "datamodel_workflow.runtime.inputs.load_reference_materials", loader
    )
    context = FrozenMaterialContext(
        ApplicationSettings(), SCOPE, (), {"selected": source_document().document}
    )
    for provider in (context.sources, context.materials):
        with pytest.raises(InvalidRequest) as failure:
            await provider(request())
        assert failure.value is denied
    loader.assert_awaited_once()


@pytest.mark.asyncio
async def test_real_material_loader_checks_current_grant_and_exact_published_revision(
    monkeypatch,
):
    from MongoDBAPI import database_connector
    from datamodel_workflow.runtime import inputs

    support = source_document("support")
    settings = ApplicationSettings(
        project=ProjectConfig(project_id="project", corpus_id="corpus")
    )
    project = AsyncMock(return_value=settings.project)
    revision = SimpleNamespace(
        document=support.document, text=support.text, sections=(support.text,)
    )
    repository = SimpleNamespace(
        current_many=AsyncMock(return_value={"support": revision}),
        source_view=AsyncMock(return_value=(revision, revision, revision, True)),
    )
    monkeypatch.setattr(database_connector, "get_db", AsyncMock(return_value=object()))
    monkeypatch.setattr(
        inputs, "load_database_settings", lambda: SimpleNamespace(name="offline")
    )
    monkeypatch.setattr(inputs, "load_current_project", project)
    monkeypatch.setattr(
        inputs,
        "_runtime_corpus_source",
        lambda *_: SimpleNamespace(repository=repository),
    )
    context = FrozenMaterialContext(
        settings, SCOPE, (), {"supporting": support.document}
    )
    actual = await context.materials(request())
    assert actual["documents"][0]["document"] == support.document.model_dump(
        mode="json"
    )
    assert actual["documents"][0]["text"] == support.text
    repository.source_view.assert_awaited_once()
    project.return_value = settings.project.model_copy(
        update={
            "corpus_policy": settings.project.corpus_policy.model_copy(
                update={"read_user_ids": ()}
            )
        }
    )
    revoked = FrozenMaterialContext(
        settings, SCOPE, (), {"supporting": support.document}
    )
    with pytest.raises(CorpusReadAccessDenied):
        await revoked.materials(request())
    repository.source_view.assert_awaited_once()
    project.return_value = settings.project
    repository.source_view.return_value = (revision, revision, revision, False)
    unpublished = FrozenMaterialContext(
        settings, SCOPE, (), {"supporting": support.document}
    )
    with pytest.raises(InvalidRequest) as failure:
        await unpublished.sources(request())
    assert failure.value.code == "prompt.material.revision_mismatch"
