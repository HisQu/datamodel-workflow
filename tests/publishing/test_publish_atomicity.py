"""Offline publication recovery and exact-candidate guards."""

import asyncio
import json
from dataclasses import replace

import pytest

from datamodel_workflow.datamodel_snapshots.models import SnapshotManifest, git_blob_sha
from datamodel_workflow.publishing import (
    PublicationCandidate,
    check_candidate,
    identity,
    publish,
)
from datamodel_workflow.publishing import core as publishing
from datamodel_workflow.validation import run_check
from datamodel_workflow.validation.identity import digest, report_identity
from datamodel_workflow.validation.models import (
    RdfInput,
    SectionResult,
    ValidationInput,
    ValidationPolicy,
    ValidationReport,
)

from tests.support.publication import FakeGit, FakeOperations, real_release_bundle


def candidate() -> PublicationCandidate:
    source = b"<https://ex/O> a <http://www.w3.org/2002/07/owl#Ontology> ."
    shape = b"<https://ex/S> a <http://www.w3.org/ns/shacl#NodeShape> ."
    files = {"module.ttl": source, "shapes.ttl": shape}
    tree = identity({path: digest(content) for path, content in files.items()})
    validation = ValidationInput(
        closure_sha256="a" * 64,
        modules=(RdfInput("module.ttl", source, digest(source)),),
        abox=RdfInput("abox.ttl", b"", digest(b"")),
        shapes=RdfInput("shapes.ttl", shape, digest(shape)),
        policy=ValidationPolicy(require_reviewed=True, require_shapes=True),
        candidate_tree_sha256=tree,
    )
    return PublicationCandidate(
        "HisQu/test", "main", "a" * 40, "thread", "draft", 1, "owner", "project",
        files, {"shapes.ttl": digest(shape)}, {"generated/combined.nt": source},
        validation, "shape-review-1",
    )


def good_report() -> ValidationReport:
    passed = SectionResult("passed", "ok")
    skipped = SectionResult("skipped", "optional")
    return ValidationReport("b" * 64, {}, passed, passed, passed, passed,
                            passed, (), skipped)




@pytest.fixture(autouse=True)
def checker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(publishing, "run_check", lambda _: good_report())


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["commit", "advance", "tag", "record_tag", "latest"])
async def test_partial_release_retries_same_commit_and_tag(failure: str) -> None:
    value = candidate()
    evidence = check_candidate(value)
    git = FakeGit()
    operations = FakeOperations()
    if failure in {"advance", "tag"}:
        git.fail_at = failure
    else:
        operations.fail_at = failure
    with pytest.raises(RuntimeError):
        await publish(value, evidence.acknowledgement_sha256, operation_id="one", tag="main_v1.0.0",
                      version="1.0.0", git=git, operations=operations)
    commit = await publish(value, evidence.acknowledgement_sha256, operation_id="one", tag="main_v1.0.0",
                           version="1.0.0", git=git, operations=operations)
    assert commit == "c" * 40
    assert git.tags == {"main_v1.0.0": commit}
    assert git.current == commit


@pytest.mark.asyncio
async def test_moved_branch_and_existing_tag_reject_before_mutation() -> None:
    value = candidate()
    evidence = check_candidate(value)
    git = FakeGit()
    operations = FakeOperations()
    git.current = "d" * 40
    with pytest.raises(ValueError, match="branch moved"):
        await publish(value, evidence.acknowledgement_sha256, operation_id="one", tag="main_v1.0.0",
                      version="1.0.0", git=git, operations=operations)
    assert git.commits == git.advances == 0
    git.current = value.expected_head
    git.tags["main_v1.0.0"] = "e" * 40
    with pytest.raises(ValueError, match="version tag"):
        await publish(value, evidence.acknowledgement_sha256, operation_id="one", tag="main_v1.0.0",
                      version="1.0.0", git=git, operations=operations)
    assert git.commits == git.advances == 0


@pytest.mark.asyncio
async def test_tagged_operation_can_finish_after_later_branch_release() -> None:
    value = candidate()
    evidence = check_candidate(value)
    git = FakeGit()
    operations = FakeOperations()
    operations.fail_at = "latest"
    with pytest.raises(RuntimeError):
        await publish(value, evidence.acknowledgement_sha256, operation_id="one", tag="main_v1.0.0",
                      version="1.0.0", git=git, operations=operations)
    git.current = "d" * 40  # a later release already advanced the branch
    assert await publish(value, evidence.acknowledgement_sha256, operation_id="one", tag="main_v1.0.0",
                         version="1.0.0", git=git, operations=operations) == "c" * 40
    assert git.current == "d" * 40


@pytest.mark.asyncio
async def test_lost_commit_response_recreates_identical_object() -> None:
    value = candidate()
    evidence = check_candidate(value)
    git = FakeGit()
    git.fail_at = "commit_response"
    operations = FakeOperations()
    with pytest.raises(RuntimeError, match="Git commit"):
        await publish(value, evidence.acknowledgement_sha256, operation_id="one", tag="main_v1.0.0",
                      version="1.0.0", git=git, operations=operations)
    assert operations.row is not None and "commit" not in operations.row
    assert await publish(value, evidence.acknowledgement_sha256, operation_id="one", tag="main_v1.0.0",
                         version="1.0.0", git=git, operations=operations) == "c" * 40
    assert git.commits == 2 and len(git.tags) == 1


@pytest.mark.asyncio
async def test_concurrent_same_operation_converges_on_one_release() -> None:
    value = candidate()
    evidence = check_candidate(value)
    git = FakeGit()
    operations = FakeOperations()
    results = await asyncio.gather(*(
        publish(value, evidence.acknowledgement_sha256, operation_id="one", tag="main_v1.0.0",
                version="1.0.0", git=git, operations=operations)
        for _ in range(2)))
    assert results == ["c" * 40, "c" * 40]
    assert git.tags == {"main_v1.0.0": "c" * 40}


def test_review_and_import_hashes_bind_exact_candidate() -> None:
    value = candidate()
    evidence = check_candidate(value)
    assert check_candidate(replace(value, expected_head="d" * 40)).acknowledgement_sha256 != evidence.acknowledgement_sha256
    tampered = {**value.source_files, "shapes.ttl": b"different"}
    with pytest.raises(ValueError, match="imported module changed"):
        check_candidate(replace(value, source_files=tampered))
    changed = {**value.source_files, "module.ttl": b"different"}
    with pytest.raises(ValueError, match="checked source differs"):
        check_candidate(replace(value, source_files=changed))


def test_candidate_checker_keeps_imported_manifest_bytes_immutable() -> None:
    own_base = b"<https://ex/own> <https://ex/p> <https://ex/o> ."
    own_final = b"<https://ex/own> <https://ex/p> <https://ex/new> ."
    imported = b"<https://ex/import> <https://ex/p> <https://ex/o> ."
    modules = []
    for module_id, path, content in (("own", "own.ttl", own_base),
                                     ("import", "import.ttl", imported)):
        modules.append({"module_id": module_id, "ontology_iri": f"https://ex/{module_id}",
                        "declaration_present": True,
                        "tbox": {"repository": "HisQu/test", "commit_sha": "a" * 40,
                                 "path": path, "sha256": digest(content),
                                 "blob_sha": git_blob_sha(content)}, "artifacts": []})
    manifest = SnapshotManifest.model_validate_json(json.dumps({
        "root_module_ids": ["own"], "modules": modules, "import_edges": []}))
    files = {"own.ttl": digest(own_final), "import.ttl": digest(imported)}
    value = ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(RdfInput("own.ttl", own_final, digest(own_final)),
                 RdfInput("import.ttl", imported, digest(imported))),
        abox=RdfInput("abox.ttl", b"", digest(b"")),
        manifest_json=manifest.model_dump_json().encode(),
        candidate_source_hashes=files,
        candidate_tree_sha256=identity(files), candidate_owned_paths=("own.ttl",),
    )
    assert report_identity(value)[0]
    tampered = b"<https://ex/import> <https://ex/p> <https://ex/hack> ."
    changed = {**files, "import.ttl": digest(tampered)}
    with pytest.raises(ValueError, match="non-owned source changed"):
        report_identity(replace(value,
                                modules=(value.modules[0], RdfInput("import.ttl", tampered,
                                                                     digest(tampered))),
                                candidate_source_hashes=changed,
                                candidate_tree_sha256=identity(changed)))




def test_linked_ontology_is_frozen_dependency_not_git_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.undo()
    proposed, _ = real_release_bundle()
    url = "https://linked.test/ontology"
    content = b"<https://linked.test/Term> a <http://www.w3.org/2002/07/owl#Class> .\n"
    manifest = json.loads(proposed.validation.manifest_json)
    manifest.update({
        "schema_version": 2,
        "linked_data": {"policy": {}, "discovery_version": "test",
                        "canonicalizer": "test", "documents": [{
                            "requested_url": url, "final_url": url,
                            "media_type": "text/turtle", "rdf_format": "turtle",
                            "raw_sha256": digest(content), "canonical_sha256": digest(content),
                            "ontology_iris": []}], "resolutions": []},
    })
    frozen = SnapshotManifest.model_validate_json(json.dumps(manifest))
    hashes = {**proposed.validation.candidate_source_hashes, url: digest(content)}
    validation = replace(proposed.validation,
                         closure_sha256=frozen.closure_sha256,
                         manifest_json=frozen.model_dump_json().encode(),
                         modules=(*proposed.validation.modules,
                                  RdfInput(url, content, digest(content))),
                         candidate_source_hashes=hashes,
                         candidate_tree_sha256=identity(hashes))
    linked = replace(proposed, validation=validation)
    evidence = check_candidate(linked)
    assert url not in linked.source_files
    assert url not in linked.imported_hashes
    assert url not in evidence.file_hashes
    assert json.loads(evidence.receipt)["linked_dependency_hashes"] == {url: digest(content)}

    changed = b"<https://linked.test/Other> a <http://www.w3.org/2002/07/owl#Class> .\n"
    changed_hashes = {**hashes, url: digest(changed)}
    changed_validation = replace(validation,
                                 modules=(*validation.modules[:-1],
                                          RdfInput(url, changed, digest(changed))),
                                 candidate_source_hashes=changed_hashes,
                                 candidate_tree_sha256=identity(changed_hashes))
    with pytest.raises(ValueError, match="non-owned source changed"):
        check_candidate(replace(linked, validation=changed_validation))
    with pytest.raises(ValueError, match="candidate module paths differ"):
        check_candidate(replace(linked, validation=replace(
            validation, modules=validation.modules[:-1])))
    with pytest.raises(ValueError, match="invalid publication source path"):
        check_candidate(replace(linked, source_files={**linked.source_files, url: content}))


def test_real_checker_accepts_exact_owned_candidate_and_preserved_imports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.undo()  # this test exercises WP10, not the recovery fake
    proposed, final_check = real_release_bundle()
    evidence = check_candidate(proposed)
    assert evidence.report.catalogue.status == "passed"
    assert evidence.report.cqs[0].comparison.status == "passed"
    assert not run_check(final_check).blocking
    empty = b""
    with pytest.raises(ValueError, match="shape_syntax"):
        check_candidate(replace(proposed, validation=replace(
            proposed.validation, shapes=RdfInput("@publication/combined_shapes.ttl",
                                                empty, digest(empty)))))
    with pytest.raises(ValueError, match="shape_syntax"):
        check_candidate(replace(proposed, validation=replace(
            proposed.validation, shapes=None)))
    with pytest.raises(ValueError, match="shape_syntax"):
        check_candidate(replace(proposed, validation=replace(
            proposed.validation,
            policy=replace(proposed.validation.policy, max_seconds=0.001))))
