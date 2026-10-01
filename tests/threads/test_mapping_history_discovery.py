"""History discovers only exact recorded mapping pins, never current config."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

import pytest

from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
from datamodel_workflow.datamodel_snapshots.models import PinnedSource, git_blob_sha
from datamodel_workflow.extraction.candidate import prepare_mapping_candidate
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.threads.batch_inputs import BatchStartRequest
from datamodel_workflow.threads.batches import BatchService
from datamodel_workflow.threads.discovery import RecipeIdentity
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.service import ThreadService
from tests.support.extraction import extraction_contract, extraction_source

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_mapping_history_matches_frozen_source_and_excludes_source_less_or_foreign_runs(
    disposable_mongo,
):
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(
        repository,
        AcceptanceService(disposable_mongo, bounded_executor=run_bounded),
        policy=WorkerPolicy(),
    )
    batches = BatchService(service, max_batch_documents=1)
    await repository.ensure_indexes()
    source = extraction_source()
    recipe = MappingRecipe(
        recipe_id="person-name",
        revision="v1",
        subject_namespace="urn:person/",
        class_iri="https://example.test/Person",
        class_evidence_segment_id="whole",
        class_rationale="Each record names a person.",
        fields=(
            MappingField(
                segment_id="whole",
                predicate_iri="http://www.w3.org/2000/01/rdf-schema#label",
                rationale="The record supplies the name.",
            ),
        ),
    )
    content = recipe.model_dump_json().encode()
    pin = PinnedSource(
        repository="HisQu/Recipes",
        commit_sha="c" * 40,
        path="mapping/person.json",
        content=content,
        expected_blob_sha=git_blob_sha(content),
    )
    scope = ThreadScope(project_id="test", owner_id="alice")
    for identifier, owner, recorded_source in (
        ("pinned", scope, pin),
        ("source-less", scope, None),
        ("foreign", ThreadScope(project_id="test", owner_id="bob"), pin),
    ):
        candidate = prepare_mapping_candidate(
            extraction_contract(), recipe.sha256, recipe_source=recorded_source
        )
        prepared = prepare_extraction(
            candidate,
            source=source,
            intent="Map the name.",
            selection=None,
            mapping_recipe=recipe,
        )

        async def prepare_member(*_args, frozen=prepared):
            return frozen

        async def check_sources(
            _repository, item_scope, references, expected_owner=owner
        ):
            assert item_scope == expected_owner and references == (source.document,)

        await batches.start(
            owner,
            BatchStartRequest(
                batch_id=identifier,
                branch="review",
                intent=prepared.intent,
                document_ids=[source.document.document_id],
                selection=None,
                personal_prompt=None,
                task="extraction",
                candidate_sha256=candidate.candidate_sha256,
            ),
            prepare=prepare_member,
            check_frozen_sources=check_sources,
        )

    pinned_thread = await repository.get("pinned_000", scope)
    assert pinned_thread.work is not None
    assert not hasattr(pinned_thread.work, "prepared")
    selectors = {
        "repository": pin.repository,
        "commit_sha": pin.commit_sha,
        "path": pin.path,
    }
    found = await repository.list_for(
        scope, corpus_id="records", recipe=RecipeIdentity(**selectors)
    )
    assert [thread.thread_id for thread in found] == ["pinned_000"]
    for wrong in (
        {"commit_sha": "f" * 40},
        {"path": "mapping/other.json"},
        {"repository": "HisQu/Other"},
    ):
        assert (
            await repository.list_for(
                scope,
                corpus_id="records",
                recipe=RecipeIdentity(**{**selectors, **wrong}),
            )
            == []
        )
