"""Linked vocabulary bytes remain reference data across checker and editing paths."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import hashlib
import json
from dataclasses import replace

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.datamodel.snapshots.builder import build_snapshot
from datamodel_workflow.datamodel.snapshots.models import (
    ArtifactSource,
    ManifestLinkedData,
    ManifestLinkedDocument,
    ManifestLinkedResolution,
    ModuleSource,
    PinnedSource,
    SnapshotManifest,
    git_blob_sha,
)
from datamodel_workflow.datamodel.design.candidate import candidate_artifacts
from datamodel_workflow.datamodel.design.checking import DraftEditScope
from datamodel_workflow.datamodel.design.model_checks import check_candidate
from datamodel_workflow.datamodel.design.proposals import (
    ModelProposal,
    PlanProposal,
    ProposedQuery,
    ProposedQuestion,
)
from datamodel_workflow.knowledge import KnowledgeConfig, ModuleOwnership
from datamodel_workflow.knowledge.loading import knowledge_from_frozen_inputs
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ContentInput,
    RdfInput,
    RegressionFixture,
    ValidationInput,
    ValidationPolicy,
)
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.identity import digest, report_identity

OWN = "https://example.test/own#"
EXT = "https://vocabulary.test/terms#"
DOCUMENT = "https://vocabulary.test/terms"
UNDECLARED = EXT + "undocumented"
EMPTY_CATALOGUE = b'{"schema_version":1,"module_id":"core","cqs":[]}'
OWN_TURTLE = (
    f"@prefix own: <{OWN}> . "
    "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
    "own:Person a owl:Class ."
)
LINKED_TURTLE = (
    f"@prefix ext: <{EXT}> . "
    "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
    'ext:External a owl:Class ; rdfs:label "External" ; '
    'ext:undocumented "Linked-only metadata" .'
)


def _rdf(path: str, text: str) -> RdfInput:
    content = text.encode("utf-8")
    return RdfInput(path, content, digest(content))


def _inputs(
    own_turtle: str = OWN_TURTLE,
    *,
    with_catalogue: bool = False,
) -> tuple[SnapshotManifest, RdfInput, RdfInput, KnowledgeConfig]:
    own = _rdf("core.ttl", own_turtle)
    linked = _rdf(DOCUMENT, LINKED_TURTLE)
    source = PinnedSource(
        repository="owner/model",
        commit_sha="a" * 40,
        path=own.path,
        content=own.content,
        expected_blob_sha=git_blob_sha(own.content),
    )
    base = build_snapshot(
        root_module_ids=("core",),
        modules=(
            ModuleSource(
                module_id="core",
                ontology_iri=OWN,
                tbox=source,
                artifacts=(
                    ArtifactSource(
                        role="cqs",
                        source=PinnedSource(
                            repository="owner/model",
                            commit_sha="a" * 40,
                            path="core-cqs.json",
                            content=EMPTY_CATALOGUE,
                            expected_blob_sha=git_blob_sha(EMPTY_CATALOGUE),
                        ),
                    ),
                )
                if with_catalogue
                else (),
            ),
        ),
    ).manifest
    manifest = SnapshotManifest.model_validate(
        {
            **base.model_dump(mode="python"),
            "schema_version": 2,
            "linked_data": ManifestLinkedData(
                policy={"enabled": True},
                discovery_version="test-v1",
                canonicalizer="test-v1",
                documents=(
                    ManifestLinkedDocument(
                        requested_url=EXT + "External",
                        final_url=DOCUMENT,
                        media_type="text/turtle",
                        rdf_format="turtle",
                        raw_sha256=linked.sha256,
                        canonical_sha256=linked.sha256,
                        ontology_iris=(),
                    ),
                ),
                resolutions=(
                    ManifestLinkedResolution(
                        iri=EXT + "External",
                        kind="term",
                        status="resolved",
                        document_sha256=linked.sha256,
                        detail="exact IRI declared",
                    ),
                ),
            ),
        }
    )
    config = KnowledgeConfig(
        modules=(
            ModuleOwnership(
                module_id="core",
                ontology_iri=OWN,
                repository="owner/model",
                path=own.path,
                owned_namespaces=(OWN,),
            ),
        )
    )
    return manifest, own, linked, config


def _check_input(manifest: SnapshotManifest, *modules: RdfInput) -> ValidationInput:
    return ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=modules,
        abox=_rdf("source.ttl", f"<https://source.test/item> a <{EXT}External> ."),
        manifest_json=manifest.model_dump_json().encode("utf-8"),
    )


def _tree_hash(hashes: dict[str, str]) -> str:
    return hashlib.sha256(
        json.dumps(
            dict(sorted(hashes.items())),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()


def test_linked_term_is_retrievable_and_unowned_and_valid_candidate_reference():
    manifest, own, linked, config = _inputs()
    loaded = knowledge_from_frozen_inputs(
        manifest,
        (own, linked),
        config,
        token_budget=5_000,
        token_counter=lambda text: len(text.split()),
    )
    term = loaded.index.terms[EXT + "External"]
    assert term.label == "External"
    assert term.owned is False
    assert term.source_path is None

    checked = run_check(
        _check_input(manifest, own, linked), bounded_executor=run_bounded
    )
    assert checked.vocabulary.status == "passed"
    unrelated_failure = SnapshotManifest.model_validate(
        {
            **manifest.model_dump(mode="python"),
            "linked_data": manifest.linked_data.model_copy(
                update={
                    "resolutions": (
                        *manifest.linked_data.resolutions,
                        ManifestLinkedResolution(
                            iri="https://vocabulary.test/unrelated#Term",
                            kind="term",
                            status="retrieval_failed",
                            document_sha256=None,
                            detail="HTTP status 503",
                        ),
                    ),
                }
            ),
        }
    )
    assert (
        run_check(
            _check_input(unrelated_failure, own, linked), bounded_executor=run_bounded
        ).vocabulary.status
        == "passed"
    )

    proposal = ModelProposal(
        summary="Reference the linked class.",
        tbox=(
            f"@prefix own: <{OWN}> . "
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
            f"own:Person rdfs:subClassOf <{EXT}External> ."
        ),
        abox=f"<https://source.test/item> a <{EXT}External> .",
        shapes="",
    )
    candidate = candidate_artifacts(
        proposal,
        base_modules=(own, linked),
        target_module_path=own.path,
        owned_namespaces=(OWN,),
    )
    assert candidate.modules[1] is linked
    assert candidate.tbox_patch.has_changes()

    linked_bytes = (linked.content, linked.sha256)
    assert not (EXT + "External").startswith(OWN)
    with pytest.raises(InvalidRequest) as changed:
        candidate_artifacts(
            proposal.model_copy(
                update={
                    "tbox": (
                        f"<{EXT}External> "
                        '<http://www.w3.org/2000/01/rdf-schema#label> "Changed" .'
                    )
                }
            ),
            base_modules=(own, linked),
            target_module_path=own.path,
            owned_namespaces=(OWN,),
        )
    assert changed.value.code == "candidate.non_target_term_changed"
    assert (linked.content, linked.sha256) == linked_bytes
    with pytest.raises(InvalidRequest) as removed:
        candidate_artifacts(
            proposal.model_copy(
                update={
                    "tbox_removals_nt": (
                        f"<{EXT}External> "
                        '<http://www.w3.org/2000/01/rdf-schema#label> "External" .'
                    ),
                }
            ),
            base_modules=(own, linked),
            target_module_path=own.path,
            owned_namespaces=(OWN,),
        )
    assert removed.value.code == "candidate.removal_not_owned"

    assert (linked.content, linked.sha256) == linked_bytes
    assert (
        candidate_artifacts(
            proposal,
            base_modules=(own, linked),
            target_module_path=own.path,
            owned_namespaces=(OWN,),
        )
        == candidate
    )


def test_dependency_metadata_is_lookup_context_but_active_references_fail():
    manifest, own, linked, _ = _inputs()
    base = _check_input(manifest, own, linked)
    assert run_check(base, bounded_executor=run_bounded).vocabulary.status == "passed"

    root_manifest, changed_root, same_linked, _ = _inputs(
        OWN_TURTLE + f' <{OWN}Person> <{UNDECLARED}> "own use" .'
    )
    root_report = run_check(
        _check_input(root_manifest, changed_root, same_linked),
        bounded_executor=run_bounded,
    )
    assert root_report.vocabulary.status == "failed"
    assert UNDECLARED in root_report.vocabulary.issues

    abox = _rdf(
        "source.ttl",
        (
            f"<https://source.test/item> a <{EXT}External> ; "
            f'<{UNDECLARED}> "source use" .'
        ),
    )
    shape = _rdf(
        "shapes.ttl",
        (
            "@prefix sh: <http://www.w3.org/ns/shacl#> . "
            f"<https://shape.test/S> a sh:NodeShape ; sh:path <{UNDECLARED}> ."
        ),
    )
    cq = CompetencyQuestion(
        "unresolved",
        "Source metadata",
        "test:1",
        "draft:1",
        "core",
        "document",
        f"ASK {{ ?s <{UNDECLARED}> ?o }}",
    )
    fixture = RegressionFixture(
        "reviewed",
        _rdf(
            "fixture.ttl",
            f"<https://source.test/other> <{UNDECLARED}> <https://source.test/value> .",
        ),
        "review:1",
    )
    for changed in (
        replace(base, abox=abox),
        replace(base, shapes=shape),
        replace(base, cqs=(cq,)),
        replace(base, accepted_examples=(fixture,)),
    ):
        result = run_check(changed, bounded_executor=run_bounded)
        assert result.vocabulary.status == "failed"
        assert UNDECLARED in result.vocabulary.issues


def test_nonroot_git_dependency_becomes_reference_scope_when_edited():
    root_text = (
        f"@prefix own: <{OWN}> . "
        "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
        "own: a owl:Ontology ; owl:imports <https://example.test/dependency> . "
        "own:Person a owl:Class ."
    )
    dependent_text = (
        "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
        "<https://example.test/dependency> a owl:Ontology . "
        f'<{EXT}External> a owl:Class ; <{UNDECLARED}> "dependency metadata" .'
    )
    root = _rdf("root.ttl", root_text)
    dependent = _rdf("dependency.ttl", dependent_text)

    def pinned(source: RdfInput) -> PinnedSource:
        return PinnedSource(
            repository="owner/model",
            commit_sha="a" * 40,
            path=source.path,
            content=source.content,
            expected_blob_sha=git_blob_sha(source.content),
        )

    manifest = build_snapshot(
        root_module_ids=("root",),
        modules=(
            ModuleSource(module_id="root", ontology_iri=OWN, tbox=pinned(root)),
            ModuleSource(
                module_id="dependency",
                ontology_iri="https://example.test/dependency",
                tbox=pinned(dependent),
            ),
        ),
    ).manifest
    base = ValidationInput(
        manifest.closure_sha256,
        (root, dependent),
        _rdf("source.ttl", ""),
        manifest_json=manifest.model_dump_json().encode("utf-8"),
    )
    assert run_check(base, bounded_executor=run_bounded).vocabulary.status == "passed"
    hashes = {root.path: root.sha256, dependent.path: dependent.sha256}
    edited = replace(
        base,
        candidate_owned_paths=(dependent.path,),
        candidate_source_hashes=hashes,
        candidate_tree_sha256=_tree_hash(hashes),
    )
    report = run_check(edited, bounded_executor=run_bounded)
    assert report.vocabulary.status == "failed"
    assert UNDECLARED in report.vocabulary.issues


def test_strict_root_catalogue_does_not_require_readonly_git_dependency_artifacts():
    root = _rdf(
        "root.ttl",
        (
            f"@prefix own: <{OWN}> . "
            "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
            "own: a owl:Ontology ; owl:imports <https://example.test/dependency> . "
            "own:Person a owl:Class ."
        ),
    )
    dependent = _rdf(
        "dependency.ttl",
        (
            "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
            "<https://example.test/dependency> a owl:Ontology . "
            f'<{EXT}External> a owl:Class ; <{UNDECLARED}> "read-only metadata" .'
        ),
    )
    shapes = _rdf(
        "root-shapes.ttl",
        (
            f"@prefix own: <{OWN}> . "
            "@prefix sh: <http://www.w3.org/ns/shacl#> . "
            "own:Shape a sh:NodeShape ; sh:targetClass own:Person ."
        ),
    )
    catalogue_bytes = b'{"schema_version":1,"module_id":"root","cqs":[]}'
    catalogue = ContentInput("root-cqs.json", catalogue_bytes, digest(catalogue_bytes))
    bad_bytes = b'{"schema_version":1,"module_id":"dependency","cqs":[{}]}'
    bad_catalogue = ContentInput("dependency-cqs.json", bad_bytes, digest(bad_bytes))

    def pinned(path: str, content: bytes) -> PinnedSource:
        return PinnedSource(
            repository="owner/model",
            commit_sha="a" * 40,
            path=path,
            content=content,
            expected_blob_sha=git_blob_sha(content),
        )

    manifest = build_snapshot(
        root_module_ids=("root",),
        modules=(
            ModuleSource(
                module_id="root",
                ontology_iri=OWN,
                tbox=pinned(root.path, root.content),
                artifacts=(
                    ArtifactSource(
                        role="shapes", source=pinned(shapes.path, shapes.content)
                    ),
                    ArtifactSource(
                        role="cqs", source=pinned(catalogue.path, catalogue.content)
                    ),
                ),
            ),
            ModuleSource(
                module_id="dependency",
                ontology_iri="https://example.test/dependency",
                tbox=pinned(dependent.path, dependent.content),
                artifacts=(
                    ArtifactSource(
                        role="cqs",
                        source=pinned(bad_catalogue.path, bad_catalogue.content),
                    ),
                ),
            ),
        ),
    ).manifest
    checked = ValidationInput(
        manifest.closure_sha256,
        (root, dependent),
        _rdf("source.ttl", ""),
        shapes=shapes,
        policy=ValidationPolicy(require_reviewed=True),
        owned_terms=(OWN + "Person",),
        shapes_origin="root",
        shapes_review_revision="review:1",
        manifest_json=manifest.model_dump_json().encode("utf-8"),
        cq_catalogues={"root": catalogue},
    )
    report = run_check(checked, bounded_executor=run_bounded)
    assert report.vocabulary.status == "passed"
    assert report.catalogue.status == "passed"
    assert not report.blocking

    with_supplied_dependency_catalogue = replace(
        checked,
        cq_catalogues={"root": catalogue, "dependency": bad_catalogue},
    )
    supplied_report = run_check(
        with_supplied_dependency_catalogue, bounded_executor=run_bounded
    )
    assert supplied_report.catalogue.status == "failed"
    assert any(
        "dependency: submitted CQs differ" in issue
        for issue in supplied_report.catalogue.issues
    )


def test_live_draft_keeps_v2_manifest_identity_and_can_add_new_shape_file():
    manifest, own, linked, _ = _inputs(with_catalogue=True)
    catalogue = ContentInput("core-cqs.json", EMPTY_CATALOGUE, digest(EMPTY_CATALOGUE))
    base = replace(
        _check_input(manifest, own, linked), cq_catalogues={"core": catalogue}
    )
    plan = PlanProposal(
        summary="Check one external class reference.",
        questions=(
            ProposedQuestion(
                id="q1",
                question="Is the source item external?",
                rationale="The draft uses the public class.",
            ),
        ),
    )
    model = ModelProposal(
        summary="Reference the public class in an owned subclass proposal.",
        tbox=(
            f"@prefix own: <{OWN}> . "
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
            f"own:Person rdfs:subClassOf <{EXT}External> ."
        ),
        abox=f"<https://source.test/item> a <{EXT}External> .",
        shapes=(
            f"@prefix own: <{OWN}> . "
            "@prefix sh: <http://www.w3.org/ns/shacl#> . "
            f"own:Shape a sh:NodeShape ; sh:targetClass <{EXT}External> ."
        ),
        queries=(
            ProposedQuery(
                question_id="q1",
                query=f"ASK {{ ?s a <{EXT}External> }}",
            ),
        ),
    )
    result = check_candidate(
        plan,
        model,
        base=base,
        sources=(),
        target_module_id="core",
        edit=DraftEditScope(
            target_module_path=own.path,
            owned_namespaces=(OWN,),
            target_shapes_path="owned-shapes.ttl",
        ),
        bounded_executor=run_bounded,
    )
    assert result.artifacts is not None
    assert result.contracts is not None
    assert result.contracts.vocabulary.status == "passed"
    assert result.contracts.catalogue.status != "failed"
    assert "@manifest" in result.contracts.input_hashes
    assert "@candidate_tree" in result.contracts.input_hashes
    assert result.artifacts.shape_modules[0].path == "owned-shapes.ttl"


@pytest.mark.parametrize(
    "path, code",
    (
        (
            "https://other.test/shape.ttl",
            "validation.candidate.new_source_path_invalid",
        ),
        ("@proposal/shape.ttl", "validation.candidate.new_source_path_conflict"),
        ("../shape.ttl", "validation.candidate.new_source_path_invalid"),
    ),
)
def test_new_shape_path_must_be_explicit_owned_repository_source(path: str, code: str):
    manifest, own, linked, _ = _inputs()
    base = _check_input(manifest, own, linked)
    shape = _rdf(path, "")
    hashes = {
        own.path: own.sha256,
        linked.path: linked.sha256,
        shape.path: shape.sha256,
    }
    candidate = replace(
        base,
        candidate_shape_modules=(shape,),
        candidate_owned_paths=(own.path, shape.path),
        candidate_source_hashes=hashes,
        candidate_tree_sha256=_tree_hash(hashes),
    )
    before = report_identity(base)
    assert path not in (own.path, linked.path)
    with pytest.raises(InvalidRequest) as rejected:
        report_identity(candidate)
    assert rejected.value.code == code
    owned_shape = _rdf("owned-shapes.ttl", "")
    owned_hashes = {
        own.path: own.sha256,
        linked.path: linked.sha256,
        owned_shape.path: owned_shape.sha256,
    }
    owned_candidate = replace(
        candidate,
        candidate_shape_modules=(owned_shape,),
        candidate_owned_paths=(own.path, owned_shape.path),
        candidate_source_hashes=owned_hashes,
        candidate_tree_sha256=_tree_hash(owned_hashes),
    )
    assert report_identity(owned_candidate)[0] != before[0]
    assert report_identity(base) == before


def test_linked_bytes_and_url_cannot_be_omitted_changed_or_claimed_owned():
    manifest, own, linked, _ = _inputs()
    base = _check_input(manifest, own, linked)
    before = report_identity(base)
    assert linked.path in manifest.ontology_source_hashes
    with pytest.raises(InvalidRequest) as omitted:
        report_identity(replace(base, modules=(own,)))
    assert omitted.value.code == "validation.manifest.ontology_mismatch"
    altered = _rdf(DOCUMENT, LINKED_TURTLE + "\n# altered")
    assert altered.sha256 != linked.sha256 and altered.path == linked.path
    with pytest.raises(InvalidRequest) as changed:
        report_identity(replace(base, modules=(own, altered)))
    assert changed.value.code == "validation.manifest.ontology_mismatch"
    assert report_identity(base) == before

    hashes = {own.path: own.sha256, linked.path: linked.sha256}
    candidate = replace(
        base,
        candidate_source_hashes=hashes,
        candidate_tree_sha256=_tree_hash(hashes),
        candidate_owned_paths=(own.path,),
    )
    candidate_identity = report_identity(candidate)
    assert linked.path.startswith("https://")
    with pytest.raises(InvalidRequest) as owned:
        report_identity(replace(candidate, candidate_owned_paths=(linked.path,)))
    assert owned.value.code == "validation.candidate.owned_path_not_editable"

    changed_hashes = {own.path: own.sha256, altered.path: altered.sha256}
    assert changed_hashes[linked.path] != hashes[linked.path]
    with pytest.raises(InvalidRequest) as changed_candidate:
        report_identity(
            replace(
                candidate,
                modules=(own, altered),
                candidate_source_hashes=changed_hashes,
                candidate_tree_sha256=_tree_hash(changed_hashes),
            )
        )
    assert (
        changed_candidate.value.code == "validation.candidate.non_owned_source_changed"
    )
    assert report_identity(candidate) == candidate_identity


@pytest.mark.parametrize(
    ("status", "detail"),
    (
        ("retrieval_failed", "HTTP status 503"),
        ("unresolved", "exact IRI not declared in retrieved RDF"),
    ),
)
def test_missing_public_definition_reports_exact_iri_and_discovery_reason(
    status: str,
    detail: str,
):
    manifest, own, _, _ = _inputs()
    missing = SnapshotManifest.model_validate(
        {
            **manifest.model_dump(mode="python"),
            "linked_data": ManifestLinkedData(
                policy={"enabled": True},
                documents=(),
                discovery_version="test-v1",
                canonicalizer="test-v1",
                resolutions=(
                    ManifestLinkedResolution(
                        iri=EXT + "External",
                        kind="term",
                        status=status,
                        document_sha256=None,
                        detail=detail,
                    ),
                ),
            ),
        }
    )
    report = run_check(_check_input(missing, own), bounded_executor=run_bounded)
    assert report.vocabulary.status == "failed"
    assert "frozen closure" in report.vocabulary.detail
    assert EXT + "External" in report.vocabulary.issues
    assert any(
        status in issue and detail in issue for issue in report.vocabulary.issues
    )
