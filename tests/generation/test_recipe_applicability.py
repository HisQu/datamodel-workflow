"""Manual recipe selection uses existing corpus identities without changing old runs."""

import pytest
import yaml
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.applicability import (
    RecipeApplicability,
    require_applicable_sources,
)
from datamodel_workflow.generation.context import CompletionSelection, PreparedRun
from datamodel_workflow.generation.engine import prepare_annotation
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.prompt_repository import (
    BranchPrompt,
    PersonalPromptPage,
    PromptWriteReceipt,
)
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
    parse_prompt_set,
)
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.run_preview import (
    prepared_input_sha256,
    prepared_preview,
)
from tests.support.annotation import SOURCE as ANNOTATION_SOURCE, annotation_inputs
from tests.support.extraction import (
    PROMPT,
    SOURCE as EXTRACTION_SOURCE,
    extraction_contract,
    extraction_source,
)
from tests.support.modelling import SOURCE as MODEL_SOURCE, modelling_inputs
from tests.support.prompt_routes import app_with_git

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def scoped_prompt(content, *scopes):
    recipe = yaml.safe_load(content)
    recipe["applicability"] = {
        "corpora": [
            {"project_id": project, "corpus_id": corpus} for project, corpus in scopes
        ]
    }
    return yaml.safe_dump(recipe, sort_keys=False)


@pytest.mark.parametrize(
    "condition",
    [
        {"corpora": []},
        {"corpora": [{"project_id": "rg", "corpus_id": "rg"}] * 2},
        {"corpora": [{"project_id": 1, "corpus_id": "rg"}]},
        {"corpora": [{"project_id": "rg", "corpus_id": "rg", "kind": "invented"}]},
    ],
)
def test_applicability_requires_explicit_unique_existing_scope_fields(condition):
    with pytest.raises(ValidationError):
        RecipeApplicability.model_validate(condition)
    valid = parse_prompt_set(scoped_prompt(bundled_annotation_prompt(), ("rg", "rg")))
    require_applicable_sources(valid.applicability, (annotation_inputs().document,))


def test_every_source_must_match_project_and_corpus_without_document_id_inference():
    document = annotation_inputs().document.model_copy(
        update={"document_id": "non-numeric/😀"}
    )
    condition = RecipeApplicability.model_validate(
        {"corpora": [{"project_id": "rg", "corpus_id": "rg"}]}
    )
    require_applicable_sources(condition, (document,))
    require_applicable_sources(
        None, (document.model_copy(update={"corpus_id": "elsewhere"}),)
    )
    for changed in ({"project_id": "another"}, {"corpus_id": "another"}):
        with pytest.raises(InvalidRequest) as failure:
            require_applicable_sources(
                condition, (document, document.model_copy(update=changed))
            )
        assert failure.value.code == ("recipe.corpus_not_applicable")
    with pytest.raises(InvalidRequest) as failure:
        require_applicable_sources(condition, ())
    assert failure.value.code == ("recipe.corpus_not_applicable")


def test_annotation_and_modelling_freeze_applicability_and_omit_absent_metadata():
    annotation = annotation_inputs()
    original = prepare_annotation(
        annotation, prompt_yaml=bundled_annotation_prompt(), source=ANNOTATION_SOURCE
    )
    payload = yaml.safe_load(bundled_annotation_prompt())
    payload["applicability"] = None
    absent = prepare_annotation(
        annotation, prompt_yaml=yaml.safe_dump(payload), source=ANNOTATION_SOURCE
    )
    assert "applicability" not in original.model_dump(mode="json")
    assert "applicability" not in parse_prompt_set(yaml.safe_dump(payload)).model_dump(
        mode="json"
    )
    assert (
        PreparedRun.model_validate_json(original.model_dump_json()).model_dump_json()
        == original.model_dump_json()
    )
    assert original.messages == absent.messages
    scoped = prepare_annotation(
        annotation,
        prompt_yaml=scoped_prompt(bundled_annotation_prompt(), ("rg", "rg")),
        source=ANNOTATION_SOURCE,
    )
    assert scoped.messages == original.messages
    assert prepared_input_sha256(scoped) != prepared_input_sha256(original)
    assert prepared_preview(scoped).applicability == scoped.applicability
    with pytest.raises(InvalidRequest) as failure:
        prepare_annotation(
            annotation,
            prompt_yaml=scoped_prompt(bundled_annotation_prompt(), ("rg", "other")),
            source=ANNOTATION_SOURCE,
        )
    assert failure.value.code == ("recipe.corpus_not_applicable")
    model_inputs = modelling_inputs()
    model = prepare_modelling(
        model_inputs,
        prompt_yaml=scoped_prompt(bundled_modelling_prompt(), ("rg", "corpus")),
        source=MODEL_SOURCE,
    )
    assert prepared_preview(model).applicability == RecipeApplicability.model_validate(
        {
            "corpora": [{"project_id": "rg", "corpus_id": "corpus"}],
        }
    )
    with pytest.raises(InvalidRequest) as failure:
        prepare_modelling(
            model_inputs,
            prompt_yaml=scoped_prompt(bundled_modelling_prompt(), ("rg", "other")),
            source=MODEL_SOURCE,
        )
    assert failure.value.code == ("recipe.corpus_not_applicable")


def test_prompt_extraction_checks_frozen_candidate_scope_before_rendering(monkeypatch):
    source = extraction_source()
    allowed = prepare_candidate(
        prompt_source=EXTRACTION_SOURCE,
        prompt_text=scoped_prompt(PROMPT, ("test", "records")),
        contract=extraction_contract(),
    )
    baseline = prepare_candidate(
        prompt_source=EXTRACTION_SOURCE,
        prompt_text=PROMPT,
        contract=extraction_contract(),
    )
    assert "applicability" not in baseline.prompt_set.model_dump(mode="json")
    selection = CompletionSelection(provider="test", model="test")
    prepared = prepare_extraction(
        allowed, source=source, intent="Extract", selection=selection
    )
    assert prepared.candidate.candidate_sha256 != baseline.candidate_sha256
    assert (
        prepared.candidate.prompt_set.applicability == allowed.prompt_set.applicability
    )
    assert prepared.model_dump(mode="json")["candidate"]["prompt_set"][
        "applicability"
    ] == {
        "corpora": [{"project_id": "test", "corpus_id": "records"}],
    }
    called = []

    def unexpected(*args):
        called.append(True)
        raise AssertionError(
            "incompatible source must not render an executable request"
        )

    monkeypatch.setattr(
        "datamodel_workflow.extraction.engine.render_extraction_messages", unexpected
    )
    denied = prepare_candidate(
        prompt_source=EXTRACTION_SOURCE,
        prompt_text=scoped_prompt(PROMPT, ("test", "another")),
        contract=extraction_contract(),
    )
    with pytest.raises(InvalidRequest) as failure:
        prepare_extraction(denied, source=source, intent="Extract", selection=selection)
    assert failure.value.code == ("recipe.corpus_not_applicable")
    assert called == []


@pytest.mark.asyncio
async def test_personal_catalogue_save_and_exact_revision_retain_condition(monkeypatch):
    content = scoped_prompt(bundled_annotation_prompt(), ("rg", "rg"))
    current = [BranchPrompt("a" * 40, content, "b" * 40)]
    writes = []

    def reader(*args):
        return current[0]

    def writer(repository, branch, path, text, expected):
        writes.append((text, expected))
        current[0] = BranchPrompt("e" * 40, text, "f" * 40)
        return PromptWriteReceipt("e" * 40, "f" * 40)

    monkeypatch.setattr(
        "datamodel_workflow.routes.prompts.read_pinned_prompt", lambda source: content
    )
    app = app_with_git(
        reader,
        writer,
        lister=lambda *args: PersonalPromptPage(
            (("rg_annotation_v1", current[0]),), None
        ),
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        catalogue = await client.get("/api/prompt-sets/personal")
        assert catalogue.status_code == 200
        assert (
            catalogue.json()["items"][0]["applicability"]
            == yaml.safe_load(content)["applicability"]
        )
        route = "/api/prompt-sets/personal/rg_annotation_v1"
        assert (
            await client.put(
                route, json={"content": content, "expected_blob_sha": "c" * 40}
            )
        ).status_code == 409
        assert writes == []
        saved = await client.put(
            route, json={"content": content, "expected_blob_sha": "b" * 40}
        )
        assert saved.status_code == 200, saved.text
        selected = await client.get(
            "/api/prompt-sets/personal/alice/rg_annotation_v1",
            params={"commit_sha": "e" * 40},
        )
    assert (
        selected.json()["prompt_set"]["applicability"]
        == catalogue.json()["items"][0]["applicability"]
    )
    assert writes == [(content, "b" * 40)]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_manual_preview_drift_and_batch_rejection_share_preparation(model_http):
    client, service, database, state = model_http
    original_yaml = scoped_prompt(bundled_modelling_prompt(), ("rg", "corpus"))
    state["prompt_yaml"] = original_yaml
    created = (
        await client.post(
            "/api/threads/intents",
            json={
                "thread_id": "applicable",
                "task": "datamodel",
                "branch": "proposal",
                "document_ids": ["s1"],
                "intent": "Model the request",
            },
        )
    ).json()
    body = {
        "expected_revision": created["revision"],
        "document_ids": ["s1"],
        "intent_item_id": "applicable:initial",
        "selection": {"provider": "test", "model": "test"},
    }
    preview = await client.post("/api/threads/applicable/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    original_hash = preview.json()["prepared_input_sha256"]
    state["prompt_yaml"] = scoped_prompt(
        bundled_modelling_prompt(), ("rg", "corpus"), ("other", "corpus")
    )
    changed = await client.post("/api/threads/applicable/model-preview", json=body)
    assert changed.status_code == 200
    assert changed.json()["prepared_input_sha256"] != original_hash
    denied = await client.post(
        "/api/threads/applicable/model",
        json={**body, "expected_prepared_sha256": original_hash},
    )
    assert denied.status_code == 409
    assert await database.thread_items.count_documents({"type": "attempt_started"}) == 0
    state["prompt_yaml"] = original_yaml
    queued = await client.post(
        "/api/threads/applicable/model",
        json={**body, "expected_prepared_sha256": original_hash},
    )
    assert queued.status_code == 202, queued.text
    before = await service.repository.get(
        "applicable", ThreadScope(project_id="rg", owner_id="alice")
    )
    frozen = prepared_input_sha256(await service.repository.prepared_for(before))
    state["prompt_yaml"] = scoped_prompt(bundled_modelling_prompt(), ("rg", "wrong"))
    batch = await client.post(
        "/api/thread-batches",
        json={
            "batch_id": "inapplicable",
            "branch": "proposal",
            "task": "datamodel",
            "document_ids": ["s1", "s2"],
            "intent": "Model",
            "selection": {"provider": "test", "model": "test"},
        },
    )
    assert batch.status_code == 422, batch.text
    assert await database.threads.count_documents({"batch_id": "inapplicable"}) == 0
    assert await database.thread_batches.find_one({"_id": "inapplicable"}) is None
    after = await service.repository.get("applicable", before)
    assert prepared_input_sha256(await service.repository.prepared_for(after)) == frozen
    assert state["calls"] == []
