"""Runtime preparation binds exact selected artifacts through the current grant."""

from datamodel_workflow.runtime.modelling_requests import ModellingRequest

import pytest
from datamodel_workflow.core.errors import InvalidRequest
import yaml
from types import SimpleNamespace

import datamodel_workflow.runtime.modelling as runtime
import datamodel_workflow.runtime.inputs as input_runtime
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.prompts import (
    PersonalPromptChoice,
    bundled_modelling_prompt,
)
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.generation.saved_artifacts import SelectedSavedArtifact
from datamodel_workflow.generation.stages.modelling import PlanProposal
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.saved_artifacts import (
    ResolvedSavedArtifact,
    SavedArtifactSelector,
)
from datamodel_workflow.threads.run_preview import prepared_preview
from datamodel_workflow.core.text_references import document_reference
from tests.support.modelling import plan_response
from tests.support.modelling_runtime import COMMIT, modelling_runtime_fixture


@pytest.mark.asyncio
async def test_runtime_freezes_saved_selection_and_checks_grant_before_new_use(
    monkeypatch,
) -> None:
    from MongoDBAPI import database_connector

    original = runtime.source_document(
        document_reference(
            project_id="rg",
            corpus_id="rg",
            document_id="historical",
            revision="v1",
            text="Exact original evidence.",
        ),
        ("Exact original evidence.",),
    ).model_copy(update={"source_id": "search.original"})
    recipe = yaml.safe_load(bundled_modelling_prompt())
    model = recipe["stages"][1]
    model.pop("depends_on", None)
    model["inputs"] = {"plan": "external.saved_plan"}
    model["messages"][-1]["template"] = model["messages"][-1]["template"].replace(
        "{stage.plan.output}",
        "{input.plan}",
    )
    model["messages"][-1]["template"] += "\nFrozen evidence: {material.inherited}"
    recipe.update(
        schema_version=2,
        external_inputs={"saved_plan": "plan"},
        stages=[model],
        materials={"inherited": original.document.model_dump(mode="json")},
    )
    settings, build = modelling_runtime_fixture(
        monkeypatch,
        personal_prompt=yaml.safe_dump(recipe),
    )
    proposal = PlanProposal.model_validate_json(plan_response())
    digest = json_sha256(proposal.model_dump(mode="json"))
    selector = SavedArtifactSelector(
        thread_id="source",
        item_id="draft",
        stage_id="plan",
        sha256=digest,
    )
    database, repository = object(), object()
    loaded_databases = []
    resolutions, grants = [], []
    revoked = False

    async def get_db(_name):
        loaded_databases.append(database)
        return database

    async def require_sources(self, owner_id, references):
        assert self.database is database
        grants.append((owner_id, references))
        if revoked:
            raise CorpusReadAccessDenied("grant revoked")

    async def resolve(selected_repository, scope, context, **options):
        assert selected_repository is repository
        assert options["selector"] == selector
        assert context.snapshot_sha256 == build.closure_sha256
        assert (options["alias"], options["kind"]) == ("saved_plan", "plan")
        references = context.primary_sources
        assert [item.document_id for item in references] == ["first", "second"]
        await options["check_frozen_sources"](
            selected_repository,
            scope,
            (*references, original.document),
        )
        resolutions.append(selector)
        selected = SelectedSavedArtifact(
            alias="saved_plan",
            kind="plan",
            proposal=proposal,
            origin=SavedArtifactOrigin(
                thread_id="source",
                attempt_id="producer",
                item_id="draft",
                stage_id="plan",
                sha256=digest,
                draft_revision=2,
                created_at="2026-09-29T10:00:00Z",
            ),
            evidence_documents=(*references, original.document),
        )
        return ResolvedSavedArtifact(
            selected=selected,
            evidence_sources=(original,),
        )

    class Materials:
        async def current_many(self, _scope, documents):
            assert documents == ("historical",)
            return {}  # The original frozen selection already supplied this exact text.

        async def source_view(self, *_args):
            raise AssertionError(
                "inherited exact text must not be reconstructed from current sources"
            )

    monkeypatch.setattr(database_connector, "get_db", get_db)
    monkeypatch.setattr(runtime, "ThreadRepository", lambda provided: repository)
    monkeypatch.setattr(
        runtime.CurrentCorpusAccess, "require_frozen_sources", require_sources
    )
    monkeypatch.setattr(runtime, "resolve_saved_artifact", resolve)
    monkeypatch.setattr(
        input_runtime,
        "_runtime_corpus_source",
        lambda *_args: SimpleNamespace(
            repository=Materials(),
        ),
    )

    for selections in ({}, {"wrong_alias": selector}):
        with pytest.raises(InvalidRequest) as failure:
            await runtime.prepare_modelling_request(
                ModellingRequest(
                    document_ids=("first", "second"),
                    intent="Model these people.",
                    branch="main",
                    selection=CompletionSelection(provider="test", model="test"),
                    personal_prompt=PersonalPromptChoice(
                        owner_id="colleague",
                        set_id=recipe["id"],
                        commit_sha=COMMIT,
                    ),
                    artifact_inputs=selections,
                ),
                scope=ThreadScope(project_id="rg", owner_id="alice"),
                settings=settings,
            )
        assert failure.value.code == "recipe.saved_artifact_bindings_mismatch"
    assert loaded_databases == []
    prepared = await runtime.prepare_modelling_request(
        ModellingRequest(
            document_ids=("first", "second"),
            intent="Model these people.",
            branch="main",
            selection=CompletionSelection(provider="test", model="test"),
            personal_prompt=PersonalPromptChoice(
                owner_id="colleague",
                set_id=recipe["id"],
                commit_sha=COMMIT,
            ),
            artifact_inputs={"saved_plan": selector},
        ),
        scope=ThreadScope(project_id="rg", owner_id="alice"),
        settings=settings,
    )
    (selected,) = prepared.inputs.reuse.selected_artifacts
    assert selected.proposal == proposal
    assert selected.origin.attempt_id == "producer"
    assert selected.origin.draft_revision == 2
    assert grants == [("alice", selected.evidence_documents)]
    (inherited,) = prepared.inputs.evidence.reference_materials
    assert inherited == original
    assert inherited.document in selected.evidence_documents
    messages = str(prepared_preview(prepared).stages[0].messages)
    assert original.source_id in messages and original.text in messages
    assert resolutions == [selector]
    frozen_identity = prepared.input_sha256
    revoked = True
    with pytest.raises(CorpusReadAccessDenied) as failure:
        await runtime.prepare_modelling_request(
            ModellingRequest(
                document_ids=("first", "second"),
                intent="Model these people.",
                branch="main",
                selection=CompletionSelection(provider="test", model="test"),
                personal_prompt=PersonalPromptChoice(
                    owner_id="colleague",
                    set_id=recipe["id"],
                    commit_sha=COMMIT,
                ),
                artifact_inputs={"saved_plan": selector},
            ),
            scope=ThreadScope(project_id="rg", owner_id="alice"),
            settings=settings,
        )
    assert type(failure.value) is CorpusReadAccessDenied
    assert len(grants) == 2
    assert resolutions == [selector]
    assert prepared.input_sha256 == frozen_identity
