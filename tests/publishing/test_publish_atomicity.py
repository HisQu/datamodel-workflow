"""Offline publication recovery and exact-candidate guards."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from copy import deepcopy

import asyncio
import json
from dataclasses import replace

import pytest

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest, git_blob_sha
from datamodel_workflow.datamodel.publish.core import (
    PublicationCandidate,
    check_candidate,
    identity,
    publish,
)
import datamodel_workflow.datamodel.publish.core as publishing
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.identity import digest, report_identity
from datamodel_workflow.datamodel.validation.models import (
    CQResult,
    CompetencyQuestion,
    ExpectedAnswer,
    RdfInput,
    RegressionFixture,
    SectionResult,
    ValidationInput,
    ValidationPolicy,
    DatasetCheckReport,
)

from tests.support.publication import FakeGit, FakeOperations, real_release_bundle


def candidate() -> PublicationCandidate:
    source = b"<https://ex/O> a <http://www.w3.org/2002/07/owl#Ontology> ."
    shape = b"<https://ex/S> a <http://www.w3.org/ns/shacl#NodeShape> ."
    files = {"module.ttl": source, "shapes.ttl": shape}
    tree = identity({path: digest(content) for path, content in files.items()})

    def pinned(path: str) -> dict[str, str]:
        content = files[path]
        return {
            "repository": "HisQu/test",
            "commit_sha": "a" * 40,
            "path": path,
            "sha256": digest(content),
            "blob_sha": git_blob_sha(content),
        }

    manifest = SnapshotManifest.model_validate_json(
        json.dumps(
            {
                "root_module_ids": ["own"],
                "import_edges": [],
                "modules": [
                    {
                        "module_id": "own",
                        "ontology_iri": "https://ex/O",
                        "declaration_present": True,
                        "tbox": pinned("module.ttl"),
                        "artifacts": [
                            {"role": "shapes", "source": pinned("shapes.ttl")}
                        ],
                    }
                ],
            }
        )
    )
    validation = ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(RdfInput("module.ttl", source, digest(source)),),
        abox=RdfInput("abox.ttl", b"", digest(b"")),
        shapes=RdfInput("@publication/combined_shapes.ttl", shape, digest(shape)),
        policy=ValidationPolicy(require_reviewed=True, require_shapes=True),
        candidate_tree_sha256=tree,
        manifest_json=manifest.model_dump_json().encode(),
        candidate_source_hashes={
            path: digest(content) for path, content in files.items()
        },
        candidate_shape_modules=(RdfInput("shapes.ttl", shape, digest(shape)),),
    )
    return PublicationCandidate(
        "HisQu/test",
        "main",
        "a" * 40,
        "thread",
        "draft",
        1,
        "owner",
        "project",
        files,
        {"shapes.ttl": digest(shape)},
        {"generated/combined.nt": source},
        validation,
        "shape-review-1",
    )


def good_report() -> DatasetCheckReport:
    passed = SectionResult("passed", "ok")
    skipped = SectionResult("skipped", "optional")
    return DatasetCheckReport(
        "b" * 64, {}, passed, passed, passed, passed, passed, (), skipped
    )


def test_publication_gate_requires_only_applicable_current_sample_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = candidate()
    applicable = CompetencyQuestion(
        "current",
        "Current?",
        "human",
        "review:1",
        "own",
        "document",
        "ASK { ?s ?p ?o }",
    )
    inapplicable = replace(
        applicable,
        cq_id="retired",
        query=None,
        not_applicable_reason="category retired",
        applicability_review_revision="scope:1",
    )
    outside = replace(applicable, cq_id="corpus", scope="corpus")
    value = replace(
        value,
        validation=replace(value.validation, cqs=(applicable, inapplicable, outside)),
    )
    passed = SectionResult("passed", "checked")
    skipped = SectionResult("skipped", "reviewed outside current sample")
    report = replace(
        good_report(),
        cqs=(
            CQResult("current", passed, passed),
            CQResult("retired", skipped, skipped),
            CQResult("corpus", skipped, skipped),
        ),
    )
    monkeypatch.setattr(publishing, "run_check", lambda _, *, bounded_executor: report)
    assert check_candidate(value, bounded_executor=run_bounded).report.cqs == report.cqs
    monkeypatch.setattr(
        publishing,
        "run_check",
        lambda _, *, bounded_executor: replace(
            report, cqs=(CQResult("current", passed, skipped), *report.cqs[1:])
        ),
    )
    with pytest.raises(InvalidRequest) as failure:
        check_candidate(value, bounded_executor=run_bounded)
    assert failure.value.code == "publication.cq.review_required"


@pytest.fixture(autouse=True)
def checker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        publishing, "run_check", lambda _, *, bounded_executor: good_report()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure", ["commit", "advance", "tag", "record_tag", "latest"]
)
async def test_partial_release_retries_same_commit_and_tag(failure: str) -> None:
    value = candidate()
    evidence = check_candidate(value, bounded_executor=run_bounded)
    git = FakeGit()
    operations = FakeOperations()
    if failure in {"advance", "tag"}:
        git.fail_at = failure
    else:
        operations.fail_at = failure
    with pytest.raises(RuntimeError):
        await publish(
            value,
            evidence.acknowledgement_sha256,
            operation_id="one",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
    commit = await publish(
        value,
        evidence.acknowledgement_sha256,
        operation_id="one",
        tag="main_v1.0.0",
        version="1.0.0",
        git=git,
        operations=operations,
        bounded_executor=run_bounded,
    )
    assert commit == "c" * 40
    assert git.tags == {"main_v1.0.0": commit}
    assert git.current == commit


@pytest.mark.asyncio
async def test_moved_branch_and_existing_tag_reject_before_mutation() -> None:
    value = candidate()
    evidence = check_candidate(value, bounded_executor=run_bounded)
    git = FakeGit()
    operations = FakeOperations()
    git.current = "d" * 40
    with pytest.raises(InvalidRequest) as failure:
        await publish(
            value,
            evidence.acknowledgement_sha256,
            operation_id="one",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
    assert failure.value.code == "publication.branch.head_changed"
    assert git.commits == git.advances == 0
    git.current = value.expected_head
    git.tags["main_v1.0.0"] = "e" * 40
    with pytest.raises(InvalidRequest) as failure:
        await publish(
            value,
            evidence.acknowledgement_sha256,
            operation_id="one",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
    assert failure.value.code == "publication.tag.commit_conflict"
    assert git.commits == git.advances == 0


@pytest.mark.asyncio
async def test_tagged_operation_can_finish_after_later_branch_release() -> None:
    value = candidate()
    evidence = check_candidate(value, bounded_executor=run_bounded)
    git = FakeGit()
    operations = FakeOperations()
    operations.fail_at = "latest"
    with pytest.raises(RuntimeError):
        await publish(
            value,
            evidence.acknowledgement_sha256,
            operation_id="one",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
    git.current = "d" * 40  # a later release already advanced the branch
    assert (
        await publish(
            value,
            evidence.acknowledgement_sha256,
            operation_id="one",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
        == "c" * 40
    )
    assert git.current == "d" * 40


@pytest.mark.asyncio
async def test_lost_commit_response_recreates_identical_object() -> None:
    value = candidate()
    evidence = check_candidate(value, bounded_executor=run_bounded)
    git = FakeGit()
    git.fail_at = "commit_response"
    operations = FakeOperations()
    with pytest.raises(RuntimeError):
        await publish(
            value,
            evidence.acknowledgement_sha256,
            operation_id="one",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
    assert git.fail_at is None and git.commits == 1
    assert git.current == value.expected_head and not git.tags
    assert operations.row is not None and "commit" not in operations.row
    assert (
        await publish(
            value,
            evidence.acknowledgement_sha256,
            operation_id="one",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
        == "c" * 40
    )
    assert git.commits == 2 and len(git.tags) == 1


@pytest.mark.asyncio
async def test_concurrent_same_operation_converges_on_one_release() -> None:
    value = candidate()
    evidence = check_candidate(value, bounded_executor=run_bounded)
    git = FakeGit()
    operations = FakeOperations()
    results = await asyncio.gather(
        *(
            publish(
                value,
                evidence.acknowledgement_sha256,
                operation_id="one",
                tag="main_v1.0.0",
                version="1.0.0",
                git=git,
                operations=operations,
                bounded_executor=run_bounded,
            )
            for _ in range(2)
        )
    )
    assert results == ["c" * 40, "c" * 40]
    assert git.tags == {"main_v1.0.0": "c" * 40}


def test_review_and_import_hashes_bind_exact_candidate() -> None:
    value = candidate()
    evidence = check_candidate(value, bounded_executor=run_bounded)
    assert (
        check_candidate(
            replace(value, expected_head="d" * 40), bounded_executor=run_bounded
        ).acknowledgement_sha256
        != evidence.acknowledgement_sha256
    )
    tampered = {**value.source_files, "shapes.ttl": b"different"}
    with pytest.raises(IntegrityViolation) as failure:
        check_candidate(
            replace(value, source_files=tampered), bounded_executor=run_bounded
        )
    assert failure.value.code == "integrity_violation"
    changed = {**value.source_files, "module.ttl": b"different"}
    with pytest.raises(IntegrityViolation) as failure:
        check_candidate(
            replace(value, source_files=changed), bounded_executor=run_bounded
        )
    assert failure.value.code == "integrity_violation"


def test_candidate_checker_keeps_imported_manifest_bytes_immutable() -> None:
    own_base = b"<https://ex/own> <https://ex/p> <https://ex/o> ."
    own_final = b"<https://ex/own> <https://ex/p> <https://ex/new> ."
    imported = b"<https://ex/import> <https://ex/p> <https://ex/o> ."
    modules = []
    for module_id, path, content in (
        ("own", "own.ttl", own_base),
        ("import", "import.ttl", imported),
    ):
        modules.append(
            {
                "module_id": module_id,
                "ontology_iri": f"https://ex/{module_id}",
                "declaration_present": True,
                "tbox": {
                    "repository": "HisQu/test",
                    "commit_sha": "a" * 40,
                    "path": path,
                    "sha256": digest(content),
                    "blob_sha": git_blob_sha(content),
                },
                "artifacts": [],
            }
        )
    manifest = SnapshotManifest.model_validate_json(
        json.dumps({"root_module_ids": ["own"], "modules": modules, "import_edges": []})
    )
    files = {"own.ttl": digest(own_final), "import.ttl": digest(imported)}
    value = ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(
            RdfInput("own.ttl", own_final, digest(own_final)),
            RdfInput("import.ttl", imported, digest(imported)),
        ),
        abox=RdfInput("abox.ttl", b"", digest(b"")),
        manifest_json=manifest.model_dump_json().encode(),
        candidate_source_hashes=files,
        candidate_tree_sha256=identity(files),
        candidate_owned_paths=("own.ttl",),
    )
    assert report_identity(value)[0]
    tampered = b"<https://ex/import> <https://ex/p> <https://ex/hack> ."
    changed = {**files, "import.ttl": digest(tampered)}
    invalid_contract = replace(
        value,
        modules=(value.modules[0], RdfInput("import.ttl", tampered, digest(tampered))),
        candidate_source_hashes=changed,
        candidate_tree_sha256=identity(changed),
    )
    before = deepcopy(invalid_contract)
    with pytest.raises(InvalidRequest) as failure:
        report_identity(invalid_contract)
    assert failure.value.code == "validation.candidate.non_owned_source_changed"
    assert invalid_contract == before


def test_linked_ontology_is_frozen_dependency_not_git_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.undo()
    proposed, _ = real_release_bundle()
    url = "https://linked.test/ontology"
    content = b"<https://linked.test/Term> a <http://www.w3.org/2002/07/owl#Class> .\n"
    manifest = json.loads(proposed.validation.manifest_json)
    manifest.update(
        {
            "schema_version": 2,
            "linked_data": {
                "policy": {},
                "discovery_version": "test",
                "canonicalizer": "test",
                "documents": [
                    {
                        "requested_url": url,
                        "final_url": url,
                        "media_type": "text/turtle",
                        "rdf_format": "turtle",
                        "raw_sha256": digest(content),
                        "canonical_sha256": digest(content),
                        "ontology_iris": [],
                    }
                ],
                "resolutions": [],
            },
        }
    )
    frozen = SnapshotManifest.model_validate_json(json.dumps(manifest))
    hashes = {**proposed.validation.candidate_source_hashes, url: digest(content)}
    validation = replace(
        proposed.validation,
        closure_sha256=frozen.closure_sha256,
        manifest_json=frozen.model_dump_json().encode(),
        modules=(*proposed.validation.modules, RdfInput(url, content, digest(content))),
        candidate_source_hashes=hashes,
        candidate_tree_sha256=identity(hashes),
    )
    linked = replace(proposed, validation=validation)
    evidence = check_candidate(linked, bounded_executor=run_bounded)
    assert url not in linked.source_files
    assert url not in linked.imported_hashes
    assert url not in evidence.file_hashes
    assert json.loads(evidence.receipt)["linked_dependency_hashes"] == {
        url: digest(content)
    }

    changed = b"<https://linked.test/Other> a <http://www.w3.org/2002/07/owl#Class> .\n"
    changed_hashes = {**hashes, url: digest(changed)}
    changed_validation = replace(
        validation,
        modules=(*validation.modules[:-1], RdfInput(url, changed, digest(changed))),
        candidate_source_hashes=changed_hashes,
        candidate_tree_sha256=identity(changed_hashes),
    )
    input_before_rejection = replace(linked, validation=changed_validation)
    before = deepcopy(input_before_rejection)
    with pytest.raises(IntegrityViolation) as failure:
        check_candidate(input_before_rejection, bounded_executor=run_bounded)
    assert failure.value.code == "integrity_violation"
    assert input_before_rejection == before
    input_before_rejection = replace(
        linked, validation=replace(validation, modules=validation.modules[:-1])
    )
    before = deepcopy(input_before_rejection)
    with pytest.raises(IntegrityViolation) as failure:
        check_candidate(input_before_rejection, bounded_executor=run_bounded)
    assert failure.value.code == "integrity_violation"
    assert input_before_rejection == before
    with pytest.raises(InvalidRequest) as failure:
        check_candidate(
            replace(linked, source_files={**linked.source_files, url: content}),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == "publication.source.invalid_path"


def test_real_checker_accepts_exact_owned_candidate_and_preserved_imports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.undo()  # this test exercises WP10, not the recovery fake
    proposed, final_check = real_release_bundle()
    evidence = check_candidate(proposed, bounded_executor=run_bounded)
    assert evidence.report.catalogue.status == "passed"
    assert evidence.report.cqs[0].comparison.status == "passed"
    assert not run_check(final_check, bounded_executor=run_bounded).blocking
    empty = b""
    with pytest.raises(InvalidRequest) as failure:
        check_candidate(
            replace(
                proposed,
                validation=replace(
                    proposed.validation,
                    shapes=RdfInput(
                        "@publication/combined_shapes.ttl", empty, digest(empty)
                    ),
                ),
            ),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == "publication.checks.failed"
    with pytest.raises(InvalidRequest) as failure:
        check_candidate(
            replace(proposed, validation=replace(proposed.validation, shapes=None)),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == "publication.checks.failed"
    with pytest.raises(InvalidRequest) as failure:
        check_candidate(
            replace(
                proposed,
                validation=replace(
                    proposed.validation,
                    policy=replace(proposed.validation.policy, max_seconds=0.001),
                ),
            ),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == "publication.checks.failed"


def test_publication_rejects_invalid_policy_before_applicability(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.undo()
    proposed, _ = real_release_bundle()
    assert (
        check_candidate(proposed, bounded_executor=run_bounded).report.catalogue.status
        == "passed"
    )
    invalid = replace(
        proposed,
        validation=replace(
            proposed.validation,
            policy=replace(proposed.validation.policy, scope="bogus"),
        ),
    )
    input_before_rejection = invalid
    before = deepcopy(input_before_rejection)
    with pytest.raises(ValueError):
        check_candidate(input_before_rejection, bounded_executor=run_bounded)
    assert input_before_rejection == before


def test_current_sample_false_answer_can_release_without_changing_base_catalogue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.undo()
    proposed, _ = real_release_bundle()
    validation = proposed.validation
    empty = b""
    fixture_abox = validation.abox
    reviews = {
        cq.cq_id: ExpectedAnswer("current:1", ask=False) for cq in validation.cqs
    }
    fixture = RegressionFixture(
        "accepted-person",
        RdfInput("accepted.ttl", fixture_abox.content, fixture_abox.sha256),
        "fixture:1",
        {cq.cq_id: ExpectedAnswer("fixture:1", ask=True) for cq in validation.cqs},
    )
    revised = replace(
        validation,
        abox=RdfInput("abox.ttl", empty, digest(empty)),
        current_sample_expectations=reviews,
        accepted_examples=(fixture,),
    )
    evidence = check_candidate(
        replace(proposed, validation=revised), bounded_executor=run_bounded
    )
    assert evidence.report.catalogue.status == "passed"
    assert all(cq.comparison.status == "passed" for cq in evidence.report.cqs)
    assert all(
        cq.comparison.status == "passed" for cq in evidence.report.regressions[0].cqs
    )
    assert json.loads(evidence.receipt)["current_sample_expectations"]["known"] == {
        "reviewed_revision": "current:1",
        "ask": False,
        "rows": None,
    }
    catalogue = json.loads(proposed.source_files["own-cqs.json"])
    assert catalogue["cqs"][0]["expected"]["ask"] is True
    with pytest.raises(InvalidRequest) as failure:
        check_candidate(
            replace(
                proposed,
                validation=replace(
                    revised,
                    current_sample_expectations={
                        **reviews,
                        "known": ExpectedAnswer("current:2", ask=True),
                    },
                ),
            ),
            bounded_executor=run_bounded,
        )
    assert failure.value.code == "publication.checks.failed"


@pytest.mark.asyncio
@pytest.mark.parametrize("guard", ["stale_acknowledgement", "missing_review_policy"])
async def test_user_release_guards_reject_before_any_journal_or_git_write(
    guard: str,
) -> None:
    value = candidate()
    acknowledgement = check_candidate(
        value, bounded_executor=run_bounded
    ).acknowledgement_sha256
    if guard == "stale_acknowledgement":
        acknowledgement = "0" * 64
    else:
        value = replace(
            value,
            validation=replace(
                value.validation,
                policy=replace(value.validation.policy, require_reviewed=False),
            ),
        )
    git = FakeGit()
    operations = FakeOperations()
    with pytest.raises(InvalidRequest) as failure:
        await publish(
            value,
            acknowledgement,
            operation_id="one",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
    assert failure.value.code == (
        "publication.acknowledgement.stale"
        if guard == "stale_acknowledgement"
        else "publication.review.policy_required"
    )
    assert operations.row is None
    assert git.commits == git.advances == 0
    assert git.tags == {}


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"source_files": {}}, "publication.source.required"),
        (
            {"outputs": {"module.ttl": b"generated"}},
            "publication.output.source_overlap",
        ),
        (
            {"outputs": {"publication/receipt.json": b"reserved"}},
            "publication.receipt.reserved_path",
        ),
        ({"outputs": {"outside.nt": b"generated"}}, "publication.output.invalid_path"),
        ({"expected_head": ""}, "publication.review.pins_required"),
        ({"shapes_review_revision": ""}, "publication.review.pins_required"),
        (
            {"source_files": {"../outside.ttl": b"source"}},
            "publication.source.invalid_path",
        ),
        ({"source_files": {"module.ttl": b""}}, "publication.source.empty_content"),
    ],
)
def test_publication_layout_guards_identify_rule_before_checker(
    monkeypatch, changes, code
):
    baseline = candidate()
    assert (
        check_candidate(baseline, bounded_executor=run_bounded).report == good_report()
    )
    monkeypatch.setattr(
        publishing,
        "run_check",
        lambda _, *, bounded_executor: pytest.fail("Invalid layout reached checker"),
    )
    invalid = replace(baseline, **changes)
    before = deepcopy(invalid)
    with pytest.raises(InvalidRequest) as failure:
        check_candidate(invalid, bounded_executor=run_bounded)
    assert failure.value.code == code
    assert invalid == before


@pytest.mark.asyncio
async def test_edit_after_validation_invalidates_review_acknowledgement() -> None:
    original = candidate()
    reviewed = check_candidate(original, bounded_executor=run_bounded)
    files = dict(original.source_files)
    files["module.ttl"] += (
        b"\n<https://ex/NewClass> a <http://www.w3.org/2002/07/owl#Class> .\n"
    )
    manifest_data = json.loads(original.validation.manifest_json)
    pinned = manifest_data["modules"][0]["tbox"]
    pinned["sha256"] = digest(files["module.ttl"])
    pinned["blob_sha"] = git_blob_sha(files["module.ttl"])
    manifest = SnapshotManifest.model_validate_json(json.dumps(manifest_data))
    source_hashes = {path: digest(content) for path, content in files.items()}
    edited = replace(
        original,
        draft_revision=original.draft_revision + 1,
        source_files=files,
        validation=replace(
            original.validation,
            closure_sha256=manifest.closure_sha256,
            modules=(
                RdfInput(
                    "module.ttl", files["module.ttl"], source_hashes["module.ttl"]
                ),
            ),
            candidate_tree_sha256=identity(source_hashes),
            manifest_json=manifest.model_dump_json().encode(),
            candidate_source_hashes=source_hashes,
        ),
    )
    current = check_candidate(edited, bounded_executor=run_bounded)
    assert not current.report.blocking
    assert current.acknowledgement_sha256 != reviewed.acknowledgement_sha256
    git, operations = FakeGit(), FakeOperations()
    with pytest.raises(InvalidRequest) as failure:
        await publish(
            edited,
            reviewed.acknowledgement_sha256,
            operation_id="edited",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
    assert failure.value.code == "publication.acknowledgement.stale"
    assert operations.row is None
    assert git.commits == git.advances == 0 and git.tags == {}
    assert (
        await publish(
            edited,
            current.acknowledgement_sha256,
            operation_id="edited",
            tag="main_v1.0.0",
            version="1.0.0",
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
        == "c" * 40
    )
