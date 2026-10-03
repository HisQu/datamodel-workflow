"""Prospective composition uses an explicit resource policy."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from dataclasses import replace
import math

import pytest
from datamodel_workflow.core.errors import InvalidRequest

from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetChange,
    DatasetLimits,
    DatasetMember,
    DatasetSnapshot,
    check_dataset,
    compose_dataset,
    dataset_manifest_sha256,
)
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.models import (
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)


def _member(identifier: str) -> DatasetMember:
    content = (
        f"<https://example.test/{identifier}> a <https://example.test/Person> ."
    ).encode()
    source = document_reference(
        project_id="project",
        corpus_id="corpus",
        document_id=identifier,
        revision="r1",
        text=identifier,
    )
    return DatasetMember(
        identifier,
        "r1",
        source,
        RdfInput(
            f"{identifier}.ttl",
            content,
            digest(content),
        ),
    )


def _snapshot(*members: DatasetMember) -> DatasetSnapshot:
    return DatasetSnapshot("v1", dataset_manifest_sha256(members), members)


def test_limits_validate_finite_positive_values() -> None:
    valid = DatasetLimits()
    for field, value in (
        ("max_members", 0),
        ("max_changes", True),
        ("max_input_bytes", -1),
        ("max_triples", 0),
        ("max_seconds", float("nan")),
    ):
        assert type(value) is bool or not math.isfinite(value) or value <= 0
        with pytest.raises(InvalidRequest) as rejected:
            DatasetLimits(**{field: value})
        assert rejected.value.code == (
            "validation.dataset.timeout_invalid"
            if field == "max_seconds"
            else "validation.dataset.integer_limit_invalid"
        )
        assert DatasetLimits() == valid
        assert getattr(valid, field) > 0


def test_custom_member_change_byte_and_triple_limits() -> None:
    first, second = _member("first"), _member("second")
    reference = _snapshot(first)
    change = DatasetChange("add", "second", member=second)
    scope = {"project_id": "project", "corpus_id": "corpus"}
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            reference,
            (change,),
            limits=DatasetLimits(max_members=1),
            **scope,
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.member_limit"
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            _snapshot(),
            (DatasetChange("add", "first", member=first), change),
            limits=DatasetLimits(max_changes=1),
            **scope,
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.input_count_limit"
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            reference,
            (),
            limits=DatasetLimits(max_input_bytes=1),
            **scope,
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.byte_limit"
    with pytest.raises(InvalidRequest) as rejected:
        compose_dataset(
            reference,
            (change,),
            limits=DatasetLimits(max_triples=1),
            **scope,
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.triple_limit"


def test_checker_triple_policy_bounds_composition_even_with_looser_limits() -> None:
    first, second = _member("first"), _member("second")
    tbox = b"<https://example.test/Person> a <http://www.w3.org/2002/07/owl#Class> ."
    base = ValidationInput(
        "a" * 64,
        (RdfInput("core.ttl", tbox, digest(tbox)),),
        RdfInput("empty.ttl", b"", digest(b"")),
        policy=ValidationPolicy(scope="corpus", max_triples=1),
    )
    with pytest.raises(InvalidRequest) as rejected:
        check_dataset(
            base,
            _snapshot(first),
            (DatasetChange("add", "second", member=second),),
            project_id="project",
            corpus_id="corpus",
            limits=replace(DatasetLimits(), max_triples=100),
            bounded_executor=run_bounded,
        )
    assert rejected.value.code == "validation.dataset.triple_limit"
