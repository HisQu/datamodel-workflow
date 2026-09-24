"""Prospective composition uses an explicit resource policy."""

from dataclasses import replace

import pytest

from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.validation.datasets import (
    DatasetChange,
    DatasetLimits,
    DatasetMember,
    DatasetSnapshot,
    check_dataset,
    compose_dataset,
    dataset_manifest_sha256,
)
from src.datamodel_workflow.validation.identity import digest
from src.datamodel_workflow.validation.models import (
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)


def _member(identifier: str) -> DatasetMember:
    content = (f"<https://example.test/{identifier}> "
               "a <https://example.test/Person> .").encode()
    source = document_reference(
        project_id="project", corpus_id="corpus", document_id=identifier,
        revision="r1", text=identifier,
    )
    return DatasetMember(identifier, "r1", source, RdfInput(
        f"{identifier}.ttl", content, digest(content),
    ))


def _snapshot(*members: DatasetMember) -> DatasetSnapshot:
    return DatasetSnapshot("v1", dataset_manifest_sha256(members), members)


def test_limits_validate_finite_positive_values() -> None:
    for field, value in (("max_members", 0), ("max_changes", True),
                         ("max_input_bytes", -1), ("max_triples", 0),
                         ("max_seconds", float("nan"))):
        with pytest.raises(ValueError, match=field):
            DatasetLimits(**{field: value})


def test_custom_member_change_byte_and_triple_limits() -> None:
    first, second = _member("first"), _member("second")
    reference = _snapshot(first)
    change = DatasetChange("add", "second", member=second)
    scope = {"project_id": "project", "corpus_id": "corpus"}
    with pytest.raises(ValueError, match="members"):
        compose_dataset(reference, (change,), limits=DatasetLimits(max_members=1), **scope)
    with pytest.raises(ValueError, match="change limit"):
        compose_dataset(
            _snapshot(), (DatasetChange("add", "first", member=first), change),
            limits=DatasetLimits(max_changes=1), **scope,
        )
    with pytest.raises(ValueError, match="supplied RDF input"):
        compose_dataset(reference, (), limits=DatasetLimits(max_input_bytes=1), **scope)
    with pytest.raises(ValueError, match="1 triples"):
        compose_dataset(reference, (change,), limits=DatasetLimits(max_triples=1), **scope)


def test_checker_triple_policy_bounds_composition_even_with_looser_limits() -> None:
    first, second = _member("first"), _member("second")
    tbox = b"<https://example.test/Person> a <http://www.w3.org/2002/07/owl#Class> ."
    base = ValidationInput(
        "a" * 64, (RdfInput("core.ttl", tbox, digest(tbox)),),
        RdfInput("empty.ttl", b"", digest(b"")),
        policy=ValidationPolicy(scope="corpus", max_triples=1),
    )
    with pytest.raises(ValueError, match="1 triples"):
        check_dataset(
            base, _snapshot(first), (DatasetChange("add", "second", member=second),),
            project_id="project", corpus_id="corpus",
            limits=replace(DatasetLimits(), max_triples=100),
        )
