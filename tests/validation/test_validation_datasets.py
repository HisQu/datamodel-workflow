"""Draft prospective dataset checks use the existing WP10 checker."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from dataclasses import replace

import pytest
from datamodel_workflow.core.errors import InvalidRequest
from rdflib import BNode, Graph

from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.datamodel.validation.models import (
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetChange,
    DatasetMember,
    DatasetSnapshot,
    check_dataset,
    compose_dataset,
    dataset_manifest_sha256,
    member_fingerprint,
)
from datamodel_workflow.datamodel.validation.identity import digest

EX = "https://example.test/"
TBOX = f"""@prefix ex: <{EX}> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ex:Shared a owl:Class . ex:value a owl:DatatypeProperty .
"""
SHAPES = f"""@prefix ex: <{EX}> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:SharedShape a sh:NodeShape ; sh:targetClass ex:Shared ;
  sh:property [ sh:path ex:value ; sh:maxCount 1 ] .
"""


def rdf(path: str, content: str, *, format: str = "turtle") -> RdfInput:
    raw = content.encode("utf-8")
    return RdfInput(path, raw, digest(raw), format)  # type: ignore[arg-type]


def member(identifier: str, value: str, *, revision: str = "r1") -> DatasetMember:
    source = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id=identifier,
        revision=revision,
        text=value,
    )
    return DatasetMember(
        identifier,
        revision,
        source,
        rdf(
            f"{identifier}.ttl",
            f'@prefix ex: <{EX}> .\nex:shared a ex:Shared ; ex:value "{value}" .',
        ),
    )


def base() -> ValidationInput:
    return ValidationInput(
        closure_sha256="a" * 64,
        modules=(rdf("core.ttl", TBOX),),
        abox=rdf("empty.ttl", ""),
        shapes=rdf("shapes.ttl", SHAPES),
        policy=ValidationPolicy(scope="corpus"),
    )


def snapshot(
    *members: DatasetMember, revision: str = "destination-v1"
) -> DatasetSnapshot:
    return DatasetSnapshot(revision, dataset_manifest_sha256(members), members)


def test_cross_record_shape_failure_binds_exact_members_and_report() -> None:
    first, second = member("first", "one"), member("second", "two")
    checked = base()
    assert (
        run_check(
            replace(checked, abox=first.rdf), bounded_executor=run_bounded
        ).shacl.status
        == "passed"
    )
    assert (
        run_check(
            replace(checked, abox=second.rdf), bounded_executor=run_bounded
        ).shacl.status
        == "passed"
    )
    reference = snapshot(first)
    changes = (DatasetChange("add", "second", member=second),)
    result = check_dataset(
        checked,
        reference,
        changes,
        project_id="project",
        corpus_id="corpus",
        bounded_executor=run_bounded,
    )
    assert result.report.shacl.status == "failed"
    assert result.report.blocking
    assert result.composition.prior_manifest_sha256 == reference.manifest_sha256
    assert result.composition.manifest_sha256 == dataset_manifest_sha256(
        (first, second)
    )
    assert (
        result.check_sha256
        == check_dataset(
            checked,
            reference,
            changes,
            project_id="project",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        ).check_sha256
    )


def test_replace_remove_require_full_old_member_fingerprint() -> None:
    first, second = member("first", "one"), member("second", "two")
    reference = snapshot(first, second)
    old = member_fingerprint(second)
    replacement = member("second", "one", revision="r2")
    changed = check_dataset(
        base(),
        reference,
        (DatasetChange("replace", "second", old, replacement),),
        project_id="project",
        corpus_id="corpus",
        bounded_executor=run_bounded,
    )
    assert changed.report.shacl.status == "passed"
    assert changed.composition.manifest_sha256 != reference.manifest_sha256
    removed = check_dataset(
        base(),
        reference,
        (DatasetChange("remove", "second", old),),
        project_id="project",
        corpus_id="corpus",
        bounded_executor=run_bounded,
    )
    assert removed.report.shacl.status == "passed"
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            reference,
            (DatasetChange("remove", "second", "0" * 64),),
            project_id="project",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.member_snapshot_mismatch"
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            replace(reference, manifest_sha256="0" * 64),
            (),
            project_id="project",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.manifest_mismatch"
    assert member_fingerprint(replace(second, revision="different")) != old


def test_member_scope_bytes_and_operation_shape_fail_before_check() -> None:
    first = member("first", "one")
    reference = snapshot(first)
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            reference,
            (),
            project_id="other",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.member_scope_mismatch"
    corrupted = replace(first, rdf=replace(first.rdf, content=b"altered"))
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            replace(reference, members=(corrupted,)),
            (DatasetChange("remove", "first", member_fingerprint(first)),),
            project_id="project",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "rdf.input.content_hash_mismatch"
    foreign = replace(
        first, source=first.source.model_copy(update={"corpus_id": "other"})
    )
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            replace(reference, members=(foreign,)),
            (DatasetChange("remove", "first", member_fingerprint(foreign)),),
            project_id="project",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.member_scope_mismatch"
    with pytest.raises(InvalidRequest) as rejected:
        check_dataset(
            replace(base(), policy=ValidationPolicy(scope="document")),
            reference,
            (),
            project_id="project",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.corpus_scope_required"
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            reference,
            (
                DatasetChange("remove", "first", member_fingerprint(first)),
                DatasetChange("remove", "first", member_fingerprint(first)),
            ),
            project_id="project",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.change_duplicate"
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            reference,
            (DatasetChange("add", "first", member=first),),
            project_id="project",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.addition_invalid"


def test_blank_nodes_are_isolated_per_member_and_union_is_deterministic() -> None:
    source = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id="one",
        revision="r1",
        text="one",
    )
    first = DatasetMember(
        "one", "r1", source, rdf("one.nt", f'_:same <{EX}value> "one" .\n', format="nt")
    )
    second = DatasetMember(
        "two",
        "r1",
        source.model_copy(update={"document_id": "two"}),
        rdf("two.nt", f'_:same <{EX}value> "two" .\n', format="nt"),
    )
    a = compose_dataset(
        snapshot(first, second),
        (),
        project_id="project",
        corpus_id="corpus",
        bounded_executor=run_bounded,
    )
    b = compose_dataset(
        snapshot(second, first),
        (),
        project_id="project",
        corpus_id="corpus",
        bounded_executor=run_bounded,
    )
    graph = Graph().parse(data=a.abox.content.decode(), format="nt")
    assert (
        len({subject for subject in graph.subjects() if isinstance(subject, BNode)})
        == 2
    )
    assert a.abox.content == b.abox.content
    assert a.dataset_sha256 == b.dataset_sha256


def test_independent_change_order_does_not_change_dataset_identity() -> None:
    first, second = member("first", "one"), member("second", "two")
    empty = snapshot()
    changes = (
        DatasetChange("add", "second", member=second),
        DatasetChange("add", "first", member=first),
    )
    a = compose_dataset(
        empty,
        changes,
        project_id="project",
        corpus_id="corpus",
        bounded_executor=run_bounded,
    )
    b = compose_dataset(
        empty,
        tuple(reversed(changes)),
        project_id="project",
        corpus_id="corpus",
        bounded_executor=run_bounded,
    )
    assert a.dataset_sha256 == b.dataset_sha256
    assert a.changes == b.changes


def test_source_revision_change_invalidates_old_member_fingerprint() -> None:
    original = member("first", "one")
    revised_source = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id="first",
        revision="source-r2",
        text="revised source text",
    )
    revised = replace(original, source=revised_source)
    assert revised.rdf == original.rdf
    assert revised.revision == original.revision
    assert member_fingerprint(revised) != member_fingerprint(original)
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            snapshot(revised),
            (DatasetChange("remove", "first", member_fingerprint(original)),),
            project_id="project",
            corpus_id="corpus",
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.member_snapshot_mismatch"


def test_snapshot_revision_changes_dataset_and_check_identity() -> None:
    first = member("first", "one")
    original = snapshot(first, revision="destination-v1")
    revised = replace(original, revision="destination-v2")
    assert revised.members == original.members
    assert revised.manifest_sha256 == original.manifest_sha256
    first_check = check_dataset(
        base(),
        original,
        (),
        project_id="project",
        corpus_id="corpus",
        bounded_executor=run_bounded,
    )
    second_check = check_dataset(
        base(),
        revised,
        (),
        project_id="project",
        corpus_id="corpus",
        bounded_executor=run_bounded,
    )
    assert first_check.composition.abox.sha256 == second_check.composition.abox.sha256
    assert first_check.report.report_sha256 == second_check.report.report_sha256
    assert (
        first_check.composition.dataset_sha256
        != second_check.composition.dataset_sha256
    )
    assert first_check.check_sha256 != second_check.check_sha256


def test_dataset_parser_helper_fault_is_not_a_member_rejection(monkeypatch):
    from datamodel_workflow.datamodel.validation import datasets

    failure = ValueError("synthetic composition helper fault")

    def fault(*_args, **_kwargs):
        raise failure

    monkeypatch.setattr(datasets.graphs, "parse_rdf", fault)
    with pytest.raises(ValueError) as raised:
        datasets._compose_members((member("one", "value"),), 100, 100_000)
    assert raised.value is failure
