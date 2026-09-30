"""Exact release-source verification and scoped immutable storage; synthetic policy only."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from datamodel_workflow.content_hash import json_sha256
from datamodel_workflow.datamodel_snapshots.models import PinnedSource, SnapshotManifest, git_blob_sha
from datamodel_workflow.errors import IntegrityViolation, InvalidRequest, ResourceNotFound
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.release import (
    ExtractionRelease, PilotMemberEvidence, PublicationRelease, ScientificReview, release_identity,
    release_reference, verify_release,
)
from datamodel_workflow.provenance import PROVENANCE_SERIALIZER_SHA256, PROVENANCE_TERM_ROLES
from datamodel_workflow.rdf import combined_rdf_input
from datamodel_workflow.threads.extraction_releases import ExtractionReleases
from datamodel_workflow.threads.models import ThreadScope
from tests.support.extraction import PROMPT, SOURCE, extraction_contract, extraction_source, provenance_schema_input

pytest_plugins = ("tests.support.mongo",)


def _pinned(path: str, content: bytes) -> PinnedSource:
    return PinnedSource(repository="HisQu/test", commit_sha="b" * 40, path=path,
                        content=content, expected_blob_sha=git_blob_sha(content))


def release_fixture() -> ExtractionRelease:
    base = extraction_contract()
    assert base.manifest_json is not None and base.shapes is not None
    schema = provenance_schema_input()
    manifest = json.loads(base.manifest_json)
    manifest["modules"].append({
        "module_id": "provenance-fixture", "ontology_iri": "https://example.test/provenance-fixture",
        "declaration_present": False, "artifacts": [],
        "tbox": {"repository": "HisQu/dependency", "commit_sha": "c" * 40,
                 "path": schema.path, "sha256": schema.sha256, "blob_sha": git_blob_sha(schema.content)},
    })
    pinned_manifest = SnapshotManifest.model_validate_json(json.dumps(manifest))
    contract = replace(base, modules=(*base.modules, schema),
                       manifest_json=pinned_manifest.model_dump_json().encode(),
                       closure_sha256=pinned_manifest.closure_sha256,
                       shapes=combined_rdf_input("@combined-shapes.nt", (base.shapes,), max_triples=10000, format="nt"),
                       candidate_shape_modules=(base.shapes,), current_sample_expectations={})
    candidate = prepare_candidate(prompt_source=SOURCE, prompt_text=PROMPT, contract=contract)
    files = {item.path: item.sha256 for item in (*base.modules, base.shapes, *base.cq_catalogues.values())}
    receipt = json.dumps({
        "candidate_sha256": "1" * 64, "file_hashes": files,
        "checks": {**dict.fromkeys(("syntax", "vocabulary", "shape_syntax", "shacl", "catalogue"), "passed"),
                   "cqs": {"people": {"execution": "passed", "comparison": "passed"}}, "regressions": {}},
    }).encode()
    release = ExtractionRelease(
        project_id="test", owner_id="alice", branch="main", candidate=candidate,
        publication=PublicationRelease(operation_id="published", repository="HisQu/test", tag="1.0.0",
                                       commit_sha="b" * 40, receipt=_pinned("publication/receipt.json", receipt)),
        policy_source=_pinned("policy.json", json.dumps({"version": 1, "mode": "reviewed_only",
            "review_revision": "synthetic-policy-1", "validation_scope": "corpus"}).encode()),
        mapping_source=_pinned("mapping.json", json.dumps({"version": 1,
            "revision": "synthetic-mapping-1", "serializer": "dmw-symbolic-provenance-v1",
            "serializer_sha256": PROVENANCE_SERIALIZER_SHA256, "term_roles": PROVENANCE_TERM_ROLES}).encode()),
        pilot_id="pilot", pilot_members=(PilotMemberEvidence(
            source=extraction_source().document, thread_id="pilot-thread", attempt_id="attempt",
            draft_item_id="draft", draft_revision=1, review_item_id="review",
            run_input_sha256="d" * 64, output_sha256="e" * 64),),
        review=ScientificReview(decision="approved", reviewer_id="alice", rationale="Synthetic engineering test",
                                review_revision="synthetic-review-1"), approved_at=datetime.now(UTC),
        release_sha256="0" * 64,
    )
    return release.model_copy(update={"release_sha256": release_identity(release)})


def test_release_preserves_readonly_imports_and_distinct_commit_identity() -> None:
    release = release_fixture()
    verify_release(release)
    manifest = SnapshotManifest.model_validate_json(release.candidate.contract.manifest_json)
    assert manifest.modules[0].tbox.commit_sha == "a" * 40
    assert release.publication.commit_sha == "b" * 40
    receipt = json.loads(release.publication.receipt.content)
    assert "provenance-fixture.ttl" not in receipt["file_hashes"]
    assert release_reference(release).publication_commit_sha == "b" * 40


def test_release_rejects_changed_blob_even_after_envelope_rehash() -> None:
    release = release_fixture()
    changed = release.policy_source.model_copy(update={"content": release.policy_source.content + b" "})
    altered = release.model_copy(update={"policy_source": changed})
    altered = altered.model_copy(update={"release_sha256": release_identity(altered)})
    with pytest.raises(IntegrityViolation):
        verify_release(altered)


def test_release_rejects_published_source_and_unreviewed_fixture_checks() -> None:
    for change in ("source", "cq"):
        release = release_fixture()
        receipt = json.loads(release.publication.receipt.content)
        if change == "source":
            receipt["file_hashes"]["core.ttl"] = "0" * 64
        else:
            receipt["checks"]["cqs"]["people"]["comparison"] = "skipped"
        altered = release.model_copy(update={"publication": release.publication.model_copy(update={
            "receipt": _pinned("publication/receipt.json", json.dumps(receipt).encode())})})
        altered = altered.model_copy(update={"release_sha256": release_identity(altered)})
        with pytest.raises(InvalidRequest):
            verify_release(altered)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_release_store_scope_and_corruption_classification(disposable_mongo) -> None:
    release = release_fixture()
    collection = disposable_mongo.extraction_releases
    await collection.insert_one({"_id": "approval", "release_sha256": release.release_sha256,
        "project_id": "test", "owner_id": "alice", "branch": "main", "envelope": release.model_dump_json()})
    store = ExtractionReleases(disposable_mongo)
    scope = ThreadScope(project_id="test", owner_id="alice")
    assert await store.get(scope, release.release_sha256, branch="main") == release
    for other in (ThreadScope(project_id="test", owner_id="bob"), ThreadScope(project_id="other", owner_id="alice")):
        with pytest.raises(ResourceNotFound):
            await store.get(other, release.release_sha256)
    with pytest.raises(ResourceNotFound):
        await store.get(scope, release.release_sha256, branch="review")
    await collection.update_one({"_id": "approval"}, {"$set": {"envelope": "{}"}})
    with pytest.raises(IntegrityViolation):
        await store.get(scope, release.release_sha256)


def test_release_identity_changes_with_explicit_review() -> None:
    release = release_fixture()
    changed = release.model_copy(update={"review": release.review.model_copy(update={"rationale": "Another decision"})})
    assert json_sha256(changed.model_dump(mode="json")) != json_sha256(release.model_dump(mode="json"))
    with pytest.raises(IntegrityViolation):
        verify_release(changed)


def test_frozen_release_does_not_use_current_serializer_fingerprint(monkeypatch) -> None:
    release = release_fixture()
    monkeypatch.setattr("datamodel_workflow.provenance.PROVENANCE_SERIALIZER_SHA256", "f" * 64)
    verify_release(release)
    assert release_reference(release).release_sha256 == release.release_sha256


def test_fixed_provenance_contract_covers_actual_assertion_and_event_output() -> None:
    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import RDF, RDFS
    from datamodel_workflow.assertion_provenance import RecordedAssertionArtifact, emit_assertion_provenance
    from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe, map_source
    from datamodel_workflow.provenance import (
        RecordedEvent, activity, associate_plan, emit_recorded_event, entity, person, software_agent,
    )

    source = extraction_source()
    recipe = MappingRecipe(recipe_id="fixture", revision="1", subject_namespace="urn:fixture/",
        class_iri="https://example.test/Person", class_evidence_segment_id="whole",
        class_rationale="Fixture record describes a person", fields=(MappingField(
            segment_id="whole", predicate_iri=str(RDFS.label), rationale="Use the exact text"),))
    proposal = map_source(recipe, source)
    graph = Graph()
    output = entity(graph, "test", "accepted", (source.document.document_id, 1))
    action = activity(graph, "test", "acceptance", "op-1")
    emit_recorded_event(graph, RecordedEvent(kind="acceptance", project_id="test", identity=("op-1",),
        output=output, actor=person(graph, "test", "alice"), created_at=datetime.now(UTC), value="accepted"))
    associate_plan(graph, "test", action, software_agent(graph, "test", "mapper", "mapping-v1"),
                   entity(graph, "test", "recipe", recipe.sha256))
    check = emit_assertion_provenance(graph, RecordedAssertionArtifact(project_id="test", output=output,
        action=action, abox=proposal.abox, evidence=proposal.evidence, sources=(source,)))
    assert not check.issues
    schema_terms = {str(predicate) for _, predicate, _ in graph}
    schema_terms.update(str(value) for value in graph.objects(None, RDF.type) if isinstance(value, URIRef))
    # Reified RDF.object values retain the checked domain assertion's own datatype.
    schema_terms.update(str(value.datatype) for _, predicate, value in graph
                        if predicate != RDF.object and isinstance(value, Literal) and value.datatype)
    assert schema_terms <= set(PROVENANCE_TERM_ROLES.values())


def test_mapping_release_pins_recipe_origin_and_validates_every_configured_term() -> None:
    from rdflib.namespace import RDFS
    from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
    from datamodel_workflow.extraction.candidate import prepare_mapping_candidate

    base = release_fixture()
    recipe = MappingRecipe(recipe_id="fixture", revision="1", subject_namespace="urn:fixture/",
        class_iri="https://example.test/Person", class_evidence_segment_id="whole",
        class_rationale="Fixture person", fields=(MappingField(segment_id="whole",
            predicate_iri=str(RDFS.label), rationale="Use the fixture text"),))

    def mapped(value):
        pin = _pinned("recipe.json", value.model_dump_json().encode())
        candidate = prepare_mapping_candidate(base.candidate.contract, value.sha256, recipe_source=pin)
        release = base.model_copy(update={"candidate": candidate, "recipe_source": pin})
        return release.model_copy(update={"release_sha256": release_identity(release)})

    release = mapped(recipe)
    verify_release(release)
    wrong_pin = release.recipe_source.model_copy(update={"commit_sha": "c" * 40})
    changed = release.model_copy(update={"recipe_source": wrong_pin})
    changed = changed.model_copy(update={"release_sha256": release_identity(changed)})
    with pytest.raises(IntegrityViolation):
        verify_release(changed)
    undeclared = recipe.model_copy(update={"fields": (recipe.fields[0].model_copy(update={
        "predicate_iri": "https://example.test/undefined", "missing": "omit"}),)})
    with pytest.raises(InvalidRequest):
        verify_release(mapped(undeclared))


@pytest.mark.integration
@pytest.mark.asyncio
async def test_release_decision_retry_reads_recorded_authority_not_current_preparation(disposable_mongo) -> None:
    release = release_fixture()
    await disposable_mongo.extraction_releases.insert_one({"_id": "approval", "release_sha256": release.release_sha256,
        "project_id": "test", "owner_id": "alice", "branch": "main", "pilot_thread_id": "pilot-thread",
        "envelope": release.model_dump_json()})
    store = ExtractionReleases(disposable_mongo)
    scope = ThreadScope(project_id="test", owner_id="alice")
    selection = dict(publication_operation_id="published", branch="main", pilot_thread_id="pilot-thread",
        pilot_id="pilot", candidate_sha256=release.candidate.candidate_sha256,
        policy_sha256=release_reference(release).policy_sha256,
        mapping_sha256=release_reference(release).mapping_sha256, review=release.review)
    assert await store.approved_operation(scope, "approval", **selection) == release
    selection["review"] = release.review.model_copy(update={"rationale": "Different approval"})
    from datamodel_workflow.threads.repository import ThreadConflict
    with pytest.raises(ThreadConflict):
        await store.approved_operation(scope, "approval", **selection)
