"""Explicit per-preparation output choices coexist without changing installed defaults."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.datamodel_snapshots.models import SourceRequest
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.extraction.candidate import (
    prepare_candidate,
    prepare_mapping_candidate,
)
from datamodel_workflow.extraction.config import ExtractionConfig
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.limits import OutputChoice, resolve_output_choice
from datamodel_workflow.runtime import extraction, generation, modelling
from datamodel_workflow.threads.config import WorkflowConfig
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.prepared import prepared_payload, prepared_run
from datamodel_workflow.runtime.modelling_requests import ModellingRequest
from datamodel_workflow.threads.run_preview import prepared_input_sha256
from tests.support.annotation_runtime import configure_annotation_runtime
from tests.support.extraction import (
    PROMPT,
    SOURCE,
    extraction_contract,
    extraction_source,
)
from tests.support.modelling_runtime import modelling_runtime_fixture

pytest_plugins = ("tests.support.mongo", "tests.support.batches")

MANAGED = OutputChoice(max_output_tokens=None, estimated_output_tokens=2000)


@pytest.mark.parametrize(
    "value",
    [
        {},
        {"max_output_tokens": None},
        {"max_output_tokens": None, "estimated_output_tokens": 0},
        {"max_output_tokens": 0},
        {"max_output_tokens": True},
        {"max_output_tokens": None, "estimated_output_tokens": True},
        {"max_output_tokens": "4096"},
        {"max_output_tokens": None, "estimated_output_tokens": -1},
    ],
)
def test_output_choice_requires_explicit_valid_policy(value):
    with pytest.raises(ValidationError):
        OutputChoice.model_validate(value)


def test_omission_retains_defaults_and_invalid_installed_managed_policy_is_domain_error():
    capped = resolve_output_choice(
        None, max_output_tokens=4096, estimated_output_tokens=2000
    )
    assert capped.model_dump() == {"max_output_tokens": 4096}
    assert (
        resolve_output_choice(
            None, max_output_tokens=None, estimated_output_tokens=2000
        )
        == MANAGED
    )
    with pytest.raises(InvalidRequest) as failure:
        resolve_output_choice(
            None, max_output_tokens=None, estimated_output_tokens=None
        )
    assert failure.value.code == "generation.output_estimate_required"


@pytest.mark.asyncio
async def test_annotation_same_installation_freezes_capped_and_managed_choices(
    tmp_path, monkeypatch
):
    settings, body, scope, *_ = configure_annotation_runtime(tmp_path, monkeypatch)
    api = CompletionSelection(
        provider="openai", model="fixture", connection_id="personal"
    )
    local = CompletionSelection(
        provider="openai",
        model="fixture",
        connection_id="device",
        connection_mode="local",
    )
    capped_body = body.model_copy(update={"selection": api})
    capped = await generation.prepare_request(capped_body, scope, settings)
    explicit = await generation.prepare_request(
        capped_body.model_copy(
            update={"output_choice": OutputChoice(max_output_tokens=4096)}
        ),
        scope,
        settings,
    )
    assert prepared_payload(capped) == prepared_payload(explicit)
    assert "estimated_output_tokens" not in prepared_payload(capped)
    managed_body = body.model_copy(
        update={"selection": local, "output_choice": MANAGED}
    )
    managed = await generation.prepare_request(managed_body, scope, settings)
    changed = await generation.prepare_request(
        managed_body.model_copy(
            update={
                "output_choice": OutputChoice(
                    max_output_tokens=None, estimated_output_tokens=3000
                ),
            }
        ),
        scope,
        settings,
    )
    assert (managed.max_output_tokens, managed.estimated_output_tokens) == (None, 2000)
    assert prepared_input_sha256(managed) != prepared_input_sha256(changed)
    assert prepared_run(prepared_payload(managed)) == managed
    assert settings.workflow.max_output_tokens == 4096
    assert (await generation.prepare_request(capped_body, scope, settings)) == capped


@pytest.mark.asyncio
async def test_modelling_same_installation_freezes_choices_in_preview_and_history(
    monkeypatch,
):
    settings, _ = modelling_runtime_fixture(monkeypatch)
    options = dict(
        document_ids=("first", "second"),
        intent="Model these people.",
        branch="main",
        selection=CompletionSelection(provider="test", model="test"),
    )
    scope = ThreadScope(project_id="rg", owner_id="bob")
    capped = await modelling.prepare_modelling_request(
        ModellingRequest(**options), scope=scope, settings=settings
    )
    explicit = await modelling.prepare_modelling_request(
        ModellingRequest(**options, output_choice=OutputChoice(max_output_tokens=4096)),
        scope=scope,
        settings=settings,
    )
    managed = await modelling.prepare_modelling_request(
        ModellingRequest(**options, output_choice=MANAGED),
        scope=scope,
        settings=settings,
    )
    changed = await modelling.prepare_modelling_request(
        ModellingRequest(
            **options,
            output_choice=OutputChoice(
                max_output_tokens=None, estimated_output_tokens=3000
            ),
        ),
        scope=scope,
        settings=settings,
    )
    assert prepared_payload(capped) == prepared_payload(explicit)
    assert (
        "estimated_output_tokens"
        not in prepared_payload(capped)["inputs"]["execution"]["limits"]
    )
    assert (
        managed.inputs.execution.limits.max_output_tokens,
        managed.inputs.execution.limits.estimated_output_tokens,
    ) == (None, 2000)
    assert prepared_input_sha256(managed) != prepared_input_sha256(changed)
    assert prepared_run(prepared_payload(managed)) == managed
    assert settings.workflow.max_output_tokens == 4096


@pytest.mark.asyncio
async def test_draft_and_released_extraction_share_output_resolution(monkeypatch):
    from tests.support.extraction_release import release_fixture

    config = ExtractionConfig(
        prompt_source=SourceRequest("HisQu/test", "commit", "a" * 40, "prompt.yaml")
    )
    settings = ApplicationSettings(workflow=WorkflowConfig(extraction=config))
    scope = ThreadScope(project_id="test", owner_id="alice")
    source = extraction_source()
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    selection = CompletionSelection(provider="test", model="test")

    async def loaded(*_args):
        return source.document, (source.text,)

    release = release_fixture()

    async def thread_service(_settings):
        return SimpleNamespace(
            repository=SimpleNamespace(threads=SimpleNamespace(database=object()))
        )

    class Releases:
        def __init__(self, _database):
            pass

        async def get(self, selected_scope, sha256, *, branch):
            assert (
                selected_scope == scope
                and sha256 == release.release_sha256
                and branch == "main"
            )
            return release

    monkeypatch.setattr(extraction, "load_thread_document", loaded)
    monkeypatch.setattr(extraction, "ExtractionReleases", Releases)
    monkeypatch.setattr(generation, "thread_service", thread_service)
    capped = await extraction.prepare_extraction_request(
        settings, scope, candidate, "record-1", "Extract.", selection
    )
    managed = await extraction.prepare_extraction_request(
        settings,
        scope,
        candidate,
        "record-1",
        "Extract.",
        selection,
        output_choice=MANAGED,
    )
    released = await extraction.prepare_released_extraction_request(
        settings,
        scope,
        release.release_sha256,
        "record-1",
        "Extract.",
        selection,
        branch="main",
        output_choice=MANAGED,
    )
    assert (capped.max_output_tokens, capped.estimated_output_tokens) == (4096, None)
    assert "estimated_output_tokens" not in prepared_payload(capped)
    assert (managed.max_output_tokens, managed.estimated_output_tokens) == (None, 2000)
    assert (released.max_output_tokens, released.estimated_output_tokens) == (
        None,
        2000,
    )
    assert prepared_run(prepared_payload(managed)) == managed
    assert config.max_output_tokens == 4096 and config.estimated_output_tokens == 4096


@pytest.mark.asyncio
async def test_deterministic_mapping_omission_does_not_require_a_provider_reservation(
    monkeypatch,
):
    from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe

    recipe = MappingRecipe(
        recipe_id="synthetic",
        revision="1",
        subject_namespace="https://example.test/instances/",
        class_iri="https://example.test/Person",
        class_evidence_segment_id="whole",
        class_rationale="Synthetic source field denotes a person.",
        fields=(
            MappingField(
                segment_id="whole",
                predicate_iri="http://www.w3.org/2000/01/rdf-schema#label",
                rationale="Preserve the exact source field.",
            ),
        ),
    )
    candidate = prepare_mapping_candidate(extraction_contract(), recipe.sha256)
    config = ExtractionConfig(
        mapping_recipe_source=SourceRequest(
            "HisQu/test", "commit", "a" * 40, "recipe.json"
        ),
        max_output_tokens=None,
        estimated_output_tokens=None,
    )
    settings = ApplicationSettings(workflow=WorkflowConfig(extraction=config))
    source = extraction_source()

    async def loaded(*_args):
        return source.document, (source.text,)

    monkeypatch.setattr(extraction, "load_thread_document", loaded)
    run = await extraction.prepare_extraction_request(
        settings,
        ThreadScope(project_id="test", owner_id="alice"),
        candidate,
        "record-1",
        "Map.",
        None,
        mapping_recipe=recipe,
    )
    assert run.selection is None and run.mapping_recipe == recipe
    assert run.max_output_tokens is None and run.estimated_output_tokens is None


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "task", ["annotation", "datamodel", "draft-extraction", "released-extraction"]
)
async def test_batch_output_choice_is_frozen_and_replay_cannot_change_or_remove_it(
    batch_env, task
):
    from tests.support.batches import request

    env = batch_env
    body = {
        **request("output_choice_batch"),
        "output_choice": MANAGED.model_dump(mode="json"),
    }
    if "extraction" in task:
        body.update(task="extraction", candidate_sha256=env.candidate.candidate_sha256)
        if task == "released-extraction":
            body["release_sha256"] = env.release_ref.release_sha256
        else:
            body["model_draft"] = env.draft.model_dump(mode="json")
    elif task == "datamodel":
        body["task"] = task
        preview_body = {key: value for key, value in body.items() if key != "batch_id"}
        managed = await env.client.post(
            "/api/thread-batches/preview", json=preview_body
        )
        assert managed.status_code == 200, managed.text
        capped = await env.client.post(
            "/api/thread-batches/preview",
            json={
                **preview_body,
                "output_choice": {"max_output_tokens": 4096},
            },
        )
        assert capped.status_code == 200, capped.text
        assert (
            capped.json()["prepared_input_sha256"]
            != managed.json()["prepared_input_sha256"]
        )
        body["expected_prepared_sha256"] = managed.json()["prepared_input_sha256"]
    response = await env.client.post("/api/thread-batches", json=body)
    assert response.status_code == 202, response.text
    manifest = await env.db.thread_batches.find_one({"_id": body["batch_id"]})
    assert manifest["output_choice"] == MANAGED.model_dump(mode="json")
    for position in range(2):
        child = await env.repository.get(
            f"{body['batch_id']}_{position:03d}",
            ThreadScope(project_id="rg", owner_id="alice"),
        )
        run = await env.repository.prepared_for(child)
        limits = run.inputs.execution.limits if task == "datamodel" else run
        assert (limits.max_output_tokens, limits.estimated_output_tokens) == (
            None,
            2000,
        )
    assert (await env.client.post("/api/thread-batches", json=body)).status_code == 202
    changed = {
        **body,
        "output_choice": {"max_output_tokens": None, "estimated_output_tokens": 3000},
    }
    assert (
        await env.client.post("/api/thread-batches", json=changed)
    ).status_code == 409
    omitted = {key: value for key, value in body.items() if key != "output_choice"}
    assert (
        await env.client.post("/api/thread-batches", json=omitted)
    ).status_code == 409
