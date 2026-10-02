"""Exact release-source verification and scoped immutable storage; synthetic policy only."""

from __future__ import annotations

from tests.support.assertion_provenance import checked_assertion_provenance

import json

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.datamodel_snapshots.models import SnapshotManifest
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
)
from datamodel_workflow.extraction.release import (
    ProvenanceMapping,
    release_identity,
    release_reference,
    verify_release,
    require_current_provenance_mapping,
    UnsupportedProvenanceMapping,
)
from datamodel_workflow.provenance.recorded_events import (
    PROVENANCE_SERIALIZER_SHA256,
    PROVENANCE_TERM_ROLES,
)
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
        "datamodel_workflow.provenance.recorded_events.PROVENANCE_SERIALIZER_SHA256",
        "f" * 64,
    )
    verify_release(release)
    assert release_reference(release).release_sha256 == release.release_sha256


def _different_mapping_release():
    from datamodel_workflow.provenance.recorded_events import PROVENANCE_NAMESPACE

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


def test_fixed_provenance_contract_covers_actual_assertion_and_event_output() -> None:
    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import RDF, RDFS
    from datamodel_workflow.provenance.assertion_evidence import (
        RecordedAssertionArtifact,
    )
    from datamodel_workflow.corpus.mapping import MappingField, MappingRecipe
    from datamodel_workflow.steps.mapping import map_source
    from datamodel_workflow.provenance.recorded_events import (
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
    check = checked_assertion_provenance(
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


def test_release_pins_generic_recipe_bytes_without_workflow_metadata() -> None:
    from datamodel_workflow.extraction.candidate import prepare_candidate

    base = release_fixture()
    pin = pinned_release_source("recipe.yaml", b"steps: []\n")
    candidate = prepare_candidate(base.candidate.contract, recipe_source=pin)
    release = base.model_copy(update={"candidate": candidate, "recipe_source": pin})
    release = release.model_copy(update={"release_sha256": release_identity(release)})
    verify_release(release)
    changed = release.model_copy(
        update={"recipe_source": pin.model_copy(update={"commit_sha": "c" * 40})}
    )
    changed = changed.model_copy(update={"release_sha256": release_identity(changed)})
    with pytest.raises(IntegrityViolation):
        verify_release(changed)
