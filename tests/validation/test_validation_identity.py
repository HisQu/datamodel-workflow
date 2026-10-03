"""Caller identity rules reject one defect in otherwise valid neighboring inputs."""

from dataclasses import replace

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.rdf.graphs import ContentInput, verify_file
from datamodel_workflow.datamodel.validation.identity import (
    candidate_tree_identity,
    digest,
    report_identity,
)
from datamodel_workflow.datamodel.validation.models import RegressionFixture
from tests.support.extraction import extraction_contract, rdf_input


@pytest.mark.parametrize(
    "change, code",
    [
        ({"path": " source.ttl "}, "rdf.input.path_invalid"),
        ({"content": b"changed"}, "rdf.input.content_hash_mismatch"),
        ({"format": "xml"}, "rdf.input.format_unsupported"),
    ],
)
def test_rdf_input_identity_rejects_the_specific_rule(change: dict, code: str) -> None:
    source = rdf_input("source.ttl", b"")
    verify_file(source)
    with pytest.raises(InvalidRequest) as rejected:
        verify_file(replace(source, **change))
    assert rejected.value.code == code
    verify_file(source)


@pytest.mark.parametrize(
    "rule",
    [
        "closure_hash_invalid",
        "path_duplicate",
        "catalogue_byte_limit",
        "catalogues_byte_limit",
        "ontology_required",
        "question_duplicate",
        "fixture_duplicate",
    ],
)
def test_validation_input_rejects_one_identity_defect(rule: str) -> None:
    value = extraction_contract()
    fixture = RegressionFixture("fixture", rdf_input("fixture.ttl", b""), "review:1")
    oversized = b" " * 2_000_001
    shared_limit = b" " * 1_400_000
    changes = {
        "closure_hash_invalid": {"closure_sha256": "A" * 64},
        "path_duplicate": {"abox": replace(value.abox, path=value.modules[0].path)},
        "catalogue_byte_limit": {
            "cq_catalogues": {
                "core": ContentInput("large.json", oversized, digest(oversized))
            }
        },
        "catalogues_byte_limit": {
            "cq_catalogues": {
                str(index): ContentInput(
                    f"catalogue-{index}.json", shared_limit, digest(shared_limit)
                )
                for index in range(3)
            }
        },
        "ontology_required": {"modules": ()},
        "question_duplicate": {"cqs": (*value.cqs, *value.cqs)},
        "fixture_duplicate": {
            "accepted_examples": (
                fixture,
                replace(fixture, abox=rdf_input("fixture2.ttl", b"")),
            )
        },
    }
    report_identity(value)
    with pytest.raises(InvalidRequest) as rejected:
        report_identity(replace(value, **changes[rule]))
    assert rejected.value.code == f"validation.input.{rule}"
    report_identity(value)


@pytest.mark.parametrize(
    "change, code",
    [
        ({"closure_sha256": "0" * 64}, "validation.manifest.closure_hash_mismatch"),
        ({"manifest_json": b"{}"}, "validation.manifest.invalid"),
        ({"candidate_tree_sha256": "A" * 64}, "validation.candidate.tree_hash_invalid"),
        ({"manifest_json": None}, "validation.candidate.manifest_required"),
        (
            {"candidate_owned_paths": ("core.ttl", "core.ttl")},
            "validation.candidate.owned_path_duplicate",
        ),
        (
            {"candidate_owned_paths": ("unowned.ttl",)},
            "validation.candidate.owned_path_not_editable",
        ),
        (
            {"candidate_tree_sha256": "0" * 64},
            "validation.candidate.tree_hash_mismatch",
        ),
    ],
)
def test_candidate_tree_identity_rejects_one_defect(change: dict, code: str) -> None:
    value = extraction_contract()
    sources = (*value.modules, value.shapes, *value.cq_catalogues.values())
    hashes = {source.path: source.sha256 for source in sources}
    value = replace(
        value,
        shapes=replace(value.shapes, path="@combined-shapes.ttl"),
        candidate_shape_modules=(value.shapes,),
        candidate_source_hashes=hashes,
        candidate_tree_sha256=candidate_tree_identity(hashes),
    )
    report_identity(value)
    with pytest.raises(InvalidRequest) as rejected:
        report_identity(replace(value, **change))
    assert rejected.value.code == code
    report_identity(value)


def test_non_owned_edit_cannot_be_hidden_by_rehashing_the_candidate_tree() -> None:
    value = extraction_contract()
    changed = rdf_input(
        value.modules[0].path, value.modules[0].content + b"\n# changed"
    )
    hashes = {
        source.path: source.sha256
        for source in (*value.modules, value.shapes, *value.cq_catalogues.values())
    }
    valid = replace(
        value,
        shapes=replace(value.shapes, path="@combined-shapes.ttl"),
        candidate_shape_modules=(value.shapes,),
        candidate_source_hashes=hashes,
        candidate_tree_sha256=candidate_tree_identity(hashes),
    )
    report_identity(valid)
    changed_hashes = {**hashes, changed.path: changed.sha256}
    invalid = replace(
        valid,
        modules=(changed,),
        candidate_source_hashes=changed_hashes,
        candidate_tree_sha256=candidate_tree_identity(changed_hashes),
    )
    with pytest.raises(InvalidRequest) as rejected:
        report_identity(invalid)
    assert rejected.value.code == "validation.candidate.non_owned_source_changed"
    report_identity(replace(invalid, candidate_owned_paths=(changed.path,)))
