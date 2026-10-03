"""One synthetic frozen release fixture shared by contract and preparation tests."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from importlib import resources

from datamodel_workflow.datamodel.snapshots.models import (
    PinnedSource,
    SnapshotManifest,
    git_blob_sha,
)
from datamodel_workflow.extraction.candidate import (
    prepare_candidate,
    ExtractionExecutionPolicy,
)
from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.datamodel.design.checking import EvidenceRequirements
from datamodel_workflow.datamodel.design.proposals import AssertionRef
from datamodel_workflow.datamodel.validation.models import RdfTerm
from datamodel_workflow.extraction.release import (
    ExtractionRelease,
    PilotMemberEvidence,
    PublicationRelease,
    ScientificReview,
    release_identity,
)
from datamodel_workflow.provenance.recorded_events import (
    PROVENANCE_SERIALIZER_SHA256,
    PROVENANCE_SERIALIZER_VERSION,
    PROVENANCE_TERM_ROLES,
)
from datamodel_workflow.rdf.graphs import combined_rdf_input
from tests.pipeline.fixtures import EX
from tests.support.extraction import (
    extraction_contract,
    extraction_source,
    provenance_schema_input,
)


def pinned_release_source(path: str, content: bytes) -> PinnedSource:
    return PinnedSource(
        repository="HisQu/test",
        commit_sha="b" * 40,
        path=path,
        content=content,
        expected_blob_sha=git_blob_sha(content),
    )


def release_fixture(*, reviewed: bool = False) -> ExtractionRelease:
    """A synthetic release; reviewed=True also satisfies corpus acceptance review."""
    base = extraction_contract(reviewed=reviewed)
    assert base.manifest_json is not None and base.shapes is not None
    schema = provenance_schema_input()
    manifest = json.loads(base.manifest_json)
    manifest["modules"].append(
        {
            "module_id": "provenance-fixture",
            "ontology_iri": "https://example.test/provenance-fixture",
            "declaration_present": False,
            "artifacts": [],
            "tbox": {
                "repository": "HisQu/dependency",
                "commit_sha": "c" * 40,
                "path": schema.path,
                "sha256": schema.sha256,
                "blob_sha": git_blob_sha(schema.content),
            },
        }
    )
    pinned_manifest = SnapshotManifest.model_validate_json(json.dumps(manifest))
    contract = replace(
        base,
        modules=(*base.modules, schema),
        manifest_json=pinned_manifest.model_dump_json().encode(),
        closure_sha256=pinned_manifest.closure_sha256,
        shapes=combined_rdf_input(
            "@combined-shapes.nt", (base.shapes,), max_triples=10000, format="nt"
        ),
        candidate_shape_modules=(base.shapes,),
        current_sample_expectations={},
    )
    if reviewed:
        contract = replace(
            contract,
            owned_terms=("https://example.test/Person",),
            shapes_origin="reviewed-pipeline-result",
            shapes_review_revision="shapes-review-1",
        )
    candidate = prepare_candidate(
        contract,
        recipe_source=pinned_release_source(
            "recipe.yaml",
            resources.files("datamodel_workflow.generation")
            .joinpath("prompt_sets/extraction_recipe.yaml")
            .read_bytes(),
        ),
        execution_policy=ExtractionExecutionPolicy(
            evidence=EvidenceRequirements(
                required_assertions=(
                    AssertionRef(
                        subject_iri=EX + "alice",
                        predicate_iri=EX + "name",
                        object=RdfTerm("literal", "Alice"),
                    ),
                )
            ),
            guidelines=GuidelinesContext(
                allowed_labels=("Person",), text="#### Label: Person"
            ),
            limits=RunLimits(feedback_limit=0, request_token_budget=100_000),
        ),
    )
    files = {
        item.path: item.sha256
        for item in (*base.modules, base.shapes, *base.cq_catalogues.values())
    }
    receipt = json.dumps(
        {
            "candidate_sha256": "1" * 64,
            "file_hashes": files,
            "checks": {
                **dict.fromkeys(
                    ("syntax", "vocabulary", "shape_syntax", "shacl", "catalogue"),
                    "passed",
                ),
                "cqs": {"people": {"execution": "passed", "comparison": "passed"}},
                "regressions": {},
            },
        }
    ).encode()
    release = ExtractionRelease(
        project_id="test",
        owner_id="alice",
        branch="main",
        candidate=candidate,
        recipe_source=candidate.recipe_source,
        publication=PublicationRelease(
            operation_id="published",
            repository="HisQu/test",
            tag="1.0.0",
            commit_sha="b" * 40,
            receipt=pinned_release_source("publication/receipt.json", receipt),
        ),
        policy_source=pinned_release_source(
            "policy.json",
            json.dumps(
                {
                    "version": 1,
                    "mode": "reviewed_only",
                    "review_revision": "synthetic-policy-1",
                    "validation_scope": "corpus",
                }
            ).encode(),
        ),
        mapping_source=pinned_release_source(
            "mapping.json",
            json.dumps(
                {
                    "version": 1,
                    "revision": "synthetic-mapping-1",
                    "serializer": PROVENANCE_SERIALIZER_VERSION,
                    "serializer_sha256": PROVENANCE_SERIALIZER_SHA256,
                    "term_roles": PROVENANCE_TERM_ROLES,
                }
            ).encode(),
        ),
        pilot_id="pilot",
        pilot_members=(
            PilotMemberEvidence(
                source=extraction_source().document,
                thread_id="pilot-thread",
                attempt_id="attempt",
                draft_item_id="draft",
                draft_revision=1,
                review_item_id="review",
                run_input_sha256="d" * 64,
                output_sha256="e" * 64,
            ),
        ),
        review=ScientificReview(
            decision="approved",
            reviewer_id="alice",
            rationale="Synthetic engineering test",
            review_revision="synthetic-review-1",
        ),
        approved_at=datetime.now(UTC),
        release_sha256="0" * 64,
    )
    return release.model_copy(update={"release_sha256": release_identity(release)})


class ReleaseAccess:
    """Source access that only admits the test owner."""

    settings = None

    def __init__(self, database):
        self.database = database

    async def require_frozen_sources(self, owner_id, references):
        assert owner_id == "alice"


def extraction_proposal(document):
    """A provider reply that states one person, quoted from the whole source."""
    return {
        "summary": "The exact source states a person",
        "abox": f"<{EX}alice> a <{EX}Person> .",
        "evidence": [
            {
                "subject_iri": EX + "alice",
                "predicate_iri": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                "object": {"kind": "uri", "value": EX + "Person"},
                "source_id": document.source_id,
                "segment_id": "whole",
                "start": 0,
                "end": len(document.text),
                "quote": document.text,
                "basis": "explicit",
            }
        ],
    }
