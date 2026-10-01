"""Exact release-source verification and scoped immutable storage; synthetic policy only."""

from __future__ import annotations

import json
from datamodel_workflow.threads.queue import QueueSchedule

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.datamodel_snapshots.models import SnapshotManifest
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.extraction.release import (
    ProvenanceMapping,
    release_identity,
    release_reference,
    verify_release,
    require_current_provenance_mapping,
    UnsupportedProvenanceMapping,
)
from datamodel_workflow.provenance import (
    PROVENANCE_SERIALIZER_SHA256,
    PROVENANCE_TERM_ROLES,
)
from datamodel_workflow.threads.extraction_releases import (
    ExtractionReleases,
    ReleaseSelection,
)
from datamodel_workflow.core.scopes import ThreadScope
from tests.support.extraction import extraction_source

from tests.support.extraction_release import pinned_release_source, release_fixture

pytest_plugins = ("tests.support.mongo",)


def test_release_preserves_readonly_imports_and_distinct_commit_identity() -> None:
    release = release_fixture()
    verify_release(release)
    manifest = SnapshotManifest.model_validate_json(
        release.candidate.contract.manifest_json
    )
    assert manifest.modules[0].tbox.commit_sha == "a" * 40
    assert release.publication.commit_sha == "b" * 40
    receipt = json.loads(release.publication.receipt.content)
    assert "provenance-fixture.ttl" not in receipt["file_hashes"]
    assert release_reference(release).publication_commit_sha == "b" * 40


def test_release_rejects_changed_blob_even_after_envelope_rehash() -> None:
    release = release_fixture()
    changed = release.policy_source.model_copy(
        update={"content": release.policy_source.content + b" "}
    )
    altered = release.model_copy(update={"policy_source": changed})
    altered = altered.model_copy(update={"release_sha256": release_identity(altered)})
    with pytest.raises(IntegrityViolation) as rejected:
        verify_release(altered)
    assert rejected.value.code == "integrity_violation"


def test_release_rejects_published_source_and_unreviewed_fixture_checks() -> None:
    for change in ("source", "cq"):
        release = release_fixture()
        receipt = json.loads(release.publication.receipt.content)
        if change == "source":
            receipt["file_hashes"]["core.ttl"] = "0" * 64
        else:
            receipt["checks"]["cqs"]["people"]["comparison"] = "skipped"
        altered = release.model_copy(
            update={
                "publication": release.publication.model_copy(
                    update={
                        "receipt": pinned_release_source(
                            "publication/receipt.json", json.dumps(receipt).encode()
                        )
                    }
                )
            }
        )
        altered = altered.model_copy(
            update={"release_sha256": release_identity(altered)}
        )
        with pytest.raises(InvalidRequest) as rejected:
            verify_release(altered)
        assert rejected.value.code == (
            "extraction.release.published_source_mismatch"
            if change == "source"
            else "extraction.release.fixture_checks_missing"
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_release_store_scope_and_corruption_classification(
    disposable_mongo,
) -> None:
    release = release_fixture()
    collection = disposable_mongo.extraction_releases
    await collection.insert_one(
        {
            "_id": "approval",
            "release_sha256": release.release_sha256,
            "project_id": "test",
            "owner_id": "alice",
            "branch": "main",
            "envelope": release.model_dump_json(),
        }
    )
    store = ExtractionReleases(disposable_mongo)
    scope = ThreadScope(project_id="test", owner_id="alice")
    assert await store.get(scope, release.release_sha256, branch="main") == release
    for other in (
        ThreadScope(project_id="test", owner_id="bob"),
        ThreadScope(project_id="other", owner_id="alice"),
    ):
        with pytest.raises(ResourceNotFound):
            await store.get(other, release.release_sha256)
    with pytest.raises(ResourceNotFound):
        await store.get(scope, release.release_sha256, branch="review")
    await collection.update_one({"_id": "approval"}, {"$set": {"envelope": "{}"}})
    with pytest.raises(IntegrityViolation) as rejected:
        await store.get(scope, release.release_sha256)
    assert rejected.value.code == "integrity_violation"


def test_release_identity_changes_with_explicit_review() -> None:
    release = release_fixture()
    changed = release.model_copy(
        update={
            "review": release.review.model_copy(
                update={"rationale": "Another decision"}
            )
        }
    )
    assert json_sha256(changed.model_dump(mode="json")) != json_sha256(
        release.model_dump(mode="json")
    )
    with pytest.raises(IntegrityViolation) as rejected:
        verify_release(changed)
    assert rejected.value.code == "integrity_violation"


def test_frozen_release_does_not_use_current_serializer_fingerprint(
    monkeypatch,
) -> None:
    release = release_fixture()
    monkeypatch.setattr(
        "datamodel_workflow.provenance.PROVENANCE_SERIALIZER_SHA256", "f" * 64
    )
    verify_release(release)
    assert release_reference(release).release_sha256 == release.release_sha256


def _different_mapping_release():
    from datamodel_workflow.provenance import PROVENANCE_NAMESPACE

    release = release_fixture()
    mapping = json.loads(release.mapping_source.content)
    mapping["term_roles"].pop("dcterms:subject")
    mapping["serializer_sha256"] = json_sha256(
        {
            "version": mapping["serializer"],
            "namespace": PROVENANCE_NAMESPACE,
            "term_roles": mapping["term_roles"],
        }
    )
    original = json.dumps(mapping).encode()
    archived = release.model_copy(
        update={"mapping_source": pinned_release_source("mapping.json", original)}
    )
    archived = archived.model_copy(
        update={"release_sha256": release_identity(archived)}
    )
    return archived


def test_provenance_mapping_requires_current_serializer_format() -> None:
    current = release_fixture()
    mapping = json.loads(current.mapping_source.content)
    mapping["serializer"] = "dmw-symbolic-provenance-v1"
    with pytest.raises(ValidationError) as rejected:
        ProvenanceMapping.model_validate_json(json.dumps(mapping))
    assert [(error["loc"], error["type"]) for error in rejected.value.errors()] == [
        (("serializer",), "literal_error"),
    ]
    assert (
        ProvenanceMapping.model_validate_json(current.mapping_source.content)
        == current.mapping
    )
    assert current.mapping.serializer_sha256 == PROVENANCE_SERIALIZER_SHA256


def test_different_provenance_mapping_requires_republication_by_exact_code() -> None:
    current = release_fixture()
    require_current_provenance_mapping(current)
    with pytest.raises(UnsupportedProvenanceMapping) as rejected:
        require_current_provenance_mapping(_different_mapping_release())
    assert rejected.value.code == "extraction.release.provenance_mapping_unsupported"
    require_current_provenance_mapping(current)


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("current", [True, False])
async def test_worker_checks_released_mapping_before_executor(
    disposable_mongo, current
):
    from datamodel_workflow.extraction.config import ExtractionLimits
    from datamodel_workflow.extraction.prepared import prepare_extraction
    from datamodel_workflow.generation.context import CompletionSelection
    from datamodel_workflow.threads.config import WorkerPolicy
    from datamodel_workflow.threads.models import ThreadCreate
    from datamodel_workflow.threads.prepared import make_attempt
    from datamodel_workflow.threads.queue import ThreadQueue
    from datamodel_workflow.threads.repository import ThreadRepository
    from datamodel_workflow.threads.worker import ThreadWorker
    from datamodel_workflow.runtime.generation import WorkflowExecutor

    release = release_fixture() if current else _different_mapping_release()
    releases = ExtractionReleases(disposable_mongo)
    await releases.collection.insert_one(
        {
            "project_id": release.project_id,
            "owner_id": release.owner_id,
            "branch": release.branch,
            "release_sha256": release.release_sha256,
            "envelope": release.model_dump_json(),
        }
    )
    scope = ThreadScope(project_id=release.project_id, owner_id=release.owner_id)
    assert (
        await releases.get(scope, release.release_sha256)
    ).model_dump_json() == release.model_dump_json()
    prepared = prepare_extraction(
        release.candidate,
        source=extraction_source(),
        intent="Synthetic extraction",
        selection=CompletionSelection(provider="test", model="test"),
        limits=ExtractionLimits(),
        release=release_reference(release),
    )
    repository = ThreadRepository(disposable_mongo)
    thread = await repository.create(
        ThreadCreate(
            **scope.model_dump(),
            thread_id="queued-release",
            task="extraction",
            branch=release.branch,
            documents=(prepared.source.document,),
            initial_message="Extract",
        )
    )
    policy = WorkerPolicy(poll_seconds=0.01)
    queue = ThreadQueue(repository)
    attempt = make_attempt(prepared, (thread.thread_id + ":initial",)).model_copy(
        update={
            "attempt_id": "queued-attempt",
        }
    )
    await queue.enqueue(
        thread.thread_id,
        scope,
        attempt,
        prepared,
        thread.revision,
        schedule=QueueSchedule(policy=policy),
    )
    claimed = await queue.claim()
    calls = []

    async def execute(payload, context):
        calls.append(context.attempt_id)
        return await WorkflowExecutor(1)(payload, context)

    await ThreadWorker(queue, execute, policy=policy)._execute(claimed)
    observed = await repository.get(thread.thread_id, scope)
    assert calls == (["queued-attempt"] if current else [])
    assert observed.status == ("needs_input" if current else "failed")
    if not current:
        assert (
            observed.require_work().last_error
            == "provenance_mapping_requires_republish"
        )


def test_fixed_provenance_contract_covers_actual_assertion_and_event_output() -> None:
    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import RDF, RDFS
    from datamodel_workflow.assertion_provenance import (
        RecordedAssertionArtifact,
        emit_assertion_provenance,
    )
    from datamodel_workflow.corpus.mapping import (
        MappingField,
        MappingRecipe,
        map_source,
    )
    from datamodel_workflow.provenance import (
        RecordedEvent,
        activity,
        associate_plan,
        emit_recorded_event,
        entity,
        person,
        software_agent,
    )

    source = extraction_source()
    recipe = MappingRecipe(
        recipe_id="fixture",
        revision="1",
        subject_namespace="urn:fixture/",
        class_iri="https://example.test/Person",
        class_evidence_segment_id="whole",
        class_rationale="Fixture record describes a person",
        fields=(
            MappingField(
                segment_id="whole",
                predicate_iri=str(RDFS.label),
                rationale="Use the exact text",
            ),
        ),
    )
    proposal = map_source(recipe, source)
    graph = Graph()
    output = entity(graph, "test", "accepted", (source.document.document_id, 1))
    action = activity(graph, "test", "acceptance", "op-1")
    emit_recorded_event(
        graph,
        RecordedEvent(
            kind="acceptance",
            project_id="test",
            identity=("op-1",),
            output=output,
            actor=person(graph, "test", "alice"),
            created_at=datetime.now(UTC),
            value="accepted",
        ),
    )
    associate_plan(
        graph,
        "test",
        action,
        software_agent(graph, "test", "mapper", "mapping-v1"),
        entity(graph, "test", "recipe", recipe.sha256),
    )
    check = emit_assertion_provenance(
        graph,
        RecordedAssertionArtifact(
            project_id="test",
            output=output,
            action=action,
            abox=proposal.abox,
            evidence=proposal.evidence,
            sources=(source,),
        ),
    )
    assert not check.issues
    schema_terms = {str(predicate) for _, predicate, _ in graph}
    schema_terms.update(
        str(value)
        for value in graph.objects(None, RDF.type)
        if isinstance(value, URIRef)
    )
    # Reified RDF.object values retain the checked domain assertion's own datatype.
    schema_terms.update(
        str(value.datatype)
        for _, predicate, value in graph
        if predicate != RDF.object and isinstance(value, Literal) and value.datatype
    )
    assert schema_terms <= set(PROVENANCE_TERM_ROLES.values())


def test_mapping_release_pins_recipe_origin_and_validates_every_configured_term() -> (
    None
):
    from rdflib.namespace import RDFS
    from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
    from datamodel_workflow.extraction.candidate import prepare_mapping_candidate

    base = release_fixture()
    recipe = MappingRecipe(
        recipe_id="fixture",
        revision="1",
        subject_namespace="urn:fixture/",
        class_iri="https://example.test/Person",
        class_evidence_segment_id="whole",
        class_rationale="Fixture person",
        fields=(
            MappingField(
                segment_id="whole",
                predicate_iri=str(RDFS.label),
                rationale="Use the fixture text",
            ),
        ),
    )

    def mapped(value):
        pin = pinned_release_source("recipe.json", value.model_dump_json().encode())
        candidate = prepare_mapping_candidate(
            base.candidate.contract, value.sha256, recipe_source=pin
        )
        release = base.model_copy(update={"candidate": candidate, "recipe_source": pin})
        return release.model_copy(update={"release_sha256": release_identity(release)})

    release = mapped(recipe)
    verify_release(release)
    wrong_pin = release.recipe_source.model_copy(update={"commit_sha": "c" * 40})
    changed = release.model_copy(update={"recipe_source": wrong_pin})
    changed = changed.model_copy(update={"release_sha256": release_identity(changed)})
    with pytest.raises(IntegrityViolation) as rejected:
        verify_release(changed)
    assert rejected.value.code == "integrity_violation"
    undeclared = recipe.model_copy(
        update={
            "fields": (
                recipe.fields[0].model_copy(
                    update={
                        "predicate_iri": "https://example.test/undefined",
                        "missing": "omit",
                    }
                ),
            )
        }
    )
    with pytest.raises(InvalidRequest) as rejected:
        verify_release(mapped(undeclared))
    assert rejected.value.code == "extraction.release.recipe_terms_unpinned"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_release_decision_retry_reads_recorded_authority_not_current_preparation(
    disposable_mongo,
) -> None:
    release = release_fixture()
    await disposable_mongo.extraction_releases.insert_one(
        {
            "_id": "approval",
            "release_sha256": release.release_sha256,
            "project_id": "test",
            "owner_id": "alice",
            "branch": "main",
            "pilot_thread_id": "pilot-thread",
            "envelope": release.model_dump_json(),
        }
    )
    store = ExtractionReleases(disposable_mongo)
    scope = ThreadScope(project_id="test", owner_id="alice")
    selection = dict(
        publication_operation_id="published",
        branch="main",
        pilot_thread_id="pilot-thread",
        pilot_id="pilot",
        candidate_sha256=release.candidate.candidate_sha256,
        policy_sha256=release_reference(release).policy_sha256,
        mapping_sha256=release_reference(release).mapping_sha256,
        review=release.review,
    )
    selection["selection"] = ReleaseSelection(
        **{
            key: selection.pop(key)
            for key in (
                "pilot_thread_id",
                "pilot_id",
                "candidate_sha256",
                "policy_sha256",
                "mapping_sha256",
            )
        }
    )
    assert await store.approved_operation(scope, "approval", **selection) == release
    selection["review"] = release.review.model_copy(
        update={"rationale": "Different approval"}
    )
    from datamodel_workflow.threads.repository import ThreadConflict

    with pytest.raises(ThreadConflict):
        await store.approved_operation(scope, "approval", **selection)
