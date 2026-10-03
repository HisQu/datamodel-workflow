"""Bounded, draft-only prospective RDF dataset composition and checking."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Literal

from rdflib import BNode, Graph
from rdflib.term import Node


from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.rdf import graphs
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.models import (
    ValidationInput,
    DatasetCheckReport,
)


@dataclass(frozen=True)
class DatasetLimits:
    """Resource policy for one prospective composition, separate from BSON storage."""

    max_members: int = 500
    max_changes: int = 500
    max_input_bytes: int = 16_000_000
    max_triples: int = 100_000
    max_seconds: float = 30.0

    def __post_init__(self) -> None:
        for name in ("max_members", "max_changes", "max_input_bytes", "max_triples"):
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise InvalidRequest(
                    f"{name} must be a positive integer",
                    code="validation.dataset.integer_limit_invalid",
                )
        if (
            type(self.max_seconds) not in (int, float)
            or not math.isfinite(self.max_seconds)
            or self.max_seconds <= 0
        ):
            raise InvalidRequest(
                "max_seconds must be finite and positive",
                code="validation.dataset.timeout_invalid",
            )


DEFAULT_DATASET_LIMITS = DatasetLimits()


@dataclass(frozen=True)
class DatasetMember:
    member_id: str
    revision: str
    source: DocumentRef
    rdf: graphs.RdfInput


@dataclass(frozen=True)
class DatasetSnapshot:
    revision: str
    manifest_sha256: str
    members: tuple[DatasetMember, ...]


@dataclass(frozen=True)
class DatasetChange:
    kind: Literal["add", "replace", "remove"]
    member_id: str
    expected_member_sha256: str | None = None
    member: DatasetMember | None = None


@dataclass(frozen=True)
class DatasetComposition:
    abox: graphs.RdfInput
    members: tuple[DatasetMember, ...]
    prior_manifest_sha256: str
    manifest_sha256: str
    dataset_sha256: str
    snapshot_revision: str
    changes: tuple[DatasetChange, ...]


@dataclass(frozen=True)
class DatasetCheck:
    composition: DatasetComposition
    report: DatasetCheckReport
    check_sha256: str


def _valid_label(value: str, label: str) -> None:
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or len(value) > 200
    ):
        raise InvalidRequest(
            f"{label} must be a nonempty trimmed string of at most 200 characters",
            code="validation.dataset.label_invalid",
        )
    value.encode("utf-8")


def member_fingerprint(member: DatasetMember) -> str:
    """Bind logical membership, revision, source provenance and exact RDF bytes."""
    _valid_label(member.member_id, "member ID")
    _valid_label(member.revision, "member revision")
    graphs.verify_file(member.rdf)
    return json_sha256(
        (
            member.member_id,
            member.revision,
            member.source.model_dump(mode="json"),
            member.rdf.path,
            member.rdf.format,
            member.rdf.sha256,
        )
    )


def dataset_manifest_sha256(members: Sequence[DatasetMember]) -> str:
    by_id = {member.member_id: member for member in members}
    if len(by_id) != len(members):
        raise InvalidRequest(
            "dataset has duplicate member IDs",
            code="validation.dataset.member_duplicate",
        )
    return json_sha256(
        [
            (member_id, member_fingerprint(by_id[member_id]))
            for member_id in sorted(by_id)
        ]
    )


def _isolate_blank(node: Node, prefix: str) -> Node:
    return BNode(f"m{prefix}_{node}") if isinstance(node, BNode) else node


def _compose_members(
    members: tuple[DatasetMember, ...],
    max_triples: int,
    max_input_bytes: int,
) -> graphs.RdfInput:
    combined = Graph()
    for member in members:
        try:
            graph = graphs.parse_rdf(member.rdf, max_triples, max_bytes=max_input_bytes)
        except graphs.RdfParseError:
            raise InvalidRequest(
                "Dataset member RDF is invalid or exceeds the composition limits.",
                code="validation.dataset.member_rdf_invalid",
            ) from None
        prefix = member_fingerprint(member)
        for subject, predicate, obj in graph:
            combined.add(
                (
                    _isolate_blank(subject, prefix),
                    _isolate_blank(predicate, prefix),
                    _isolate_blank(obj, prefix),
                )
            )
            if len(combined) > max_triples:
                raise InvalidRequest(
                    f"prospective dataset exceeds {max_triples} triples",
                    code="validation.dataset.triple_limit",
                )
    return graphs.canonical_rdf_input("@dataset/prospective.nt", combined, format="nt")


def _apply_member_change(
    members: dict[str, DatasetMember], change: DatasetChange
) -> None:
    """Apply one exact member operation after the snapshot and input scope checks."""
    _valid_label(change.member_id, "change member ID")
    old = members.get(change.member_id)
    if change.kind == "add":
        if (
            old is not None
            or change.expected_member_sha256 is not None
            or change.member is None
        ):
            raise InvalidRequest(
                "dataset addition needs a new ID and member without old fingerprint",
                code="validation.dataset.addition_invalid",
            )
    elif change.kind in {"replace", "remove"}:
        if old is None or change.expected_member_sha256 != member_fingerprint(old):
            raise InvalidRequest(
                "dataset member changed since the expected reference snapshot",
                code="validation.dataset.member_snapshot_mismatch",
            )
        if (change.kind == "replace") != (change.member is not None):
            raise InvalidRequest(
                "replacement needs a member; removal must not carry one",
                code="validation.dataset.operation_member_invalid",
            )
    else:
        raise InvalidRequest(
            "unsupported dataset change",
            code="validation.dataset.operation_unsupported",
        )
    if change.member is None:
        members.pop(change.member_id)
    else:
        if change.member.member_id != change.member_id:
            raise InvalidRequest(
                "changed member ID differs from operation ID",
                code="validation.dataset.operation_member_mismatch",
            )
        members[change.member_id] = change.member


def compose_dataset(
    snapshot: DatasetSnapshot,
    changes: Sequence[DatasetChange],
    *,
    project_id: str,
    corpus_id: str,
    limits: DatasetLimits = DEFAULT_DATASET_LIMITS,
    bounded_executor: BoundedExecutor,
) -> DatasetComposition:
    """Apply exact member operations to one supplied, immutable reference snapshot."""
    _valid_label(project_id, "project ID")
    _valid_label(corpus_id, "corpus ID")
    _valid_label(snapshot.revision, "snapshot revision")
    if len(snapshot.members) > limits.max_members or len(changes) > limits.max_changes:
        raise InvalidRequest(
            "prospective dataset exceeds member or change limit",
            code="validation.dataset.input_count_limit",
        )
    if len({item.member_id for item in changes}) != len(changes):
        raise InvalidRequest(
            "dataset changes contain duplicate member IDs",
            code="validation.dataset.change_duplicate",
        )
    supplied = (
        *snapshot.members,
        *(change.member for change in changes if change.member),
    )
    if sum(len(member.rdf.content) for member in supplied) > limits.max_input_bytes:
        raise InvalidRequest(
            f"prospective dataset exceeds {limits.max_input_bytes} bytes of supplied RDF input",
            code="validation.dataset.byte_limit",
        )
    for member in supplied:
        if (
            member.source.project_id != project_id
            or member.source.corpus_id != corpus_id
        ):
            raise InvalidRequest(
                "dataset member belongs to another project or corpus",
                code="validation.dataset.member_scope_mismatch",
            )
        member_fingerprint(member)
    if snapshot.manifest_sha256 != dataset_manifest_sha256(snapshot.members):
        raise InvalidRequest(
            "reference dataset manifest differs from exact members",
            code="validation.dataset.manifest_mismatch",
        )
    members = {member.member_id: member for member in snapshot.members}
    operations = tuple(sorted(changes, key=lambda item: item.member_id))
    for change in operations:
        _apply_member_change(members, change)
    if len(members) > limits.max_members:
        raise InvalidRequest(
            f"prospective dataset exceeds {limits.max_members} members",
            code="validation.dataset.member_limit",
        )
    ordered = tuple(members[key] for key in sorted(members))
    abox = bounded_executor(
        _compose_members,
        (ordered, limits.max_triples, limits.max_input_bytes),
        seconds=limits.max_seconds,
        label="prospective dataset composition",
    )
    manifest_sha256 = dataset_manifest_sha256(ordered)
    dataset_sha256 = json_sha256(
        {
            "scope": (project_id, corpus_id),
            "snapshot_revision": snapshot.revision,
            "prior_manifest_sha256": snapshot.manifest_sha256,
            "changes": [
                (
                    item.kind,
                    item.member_id,
                    item.expected_member_sha256,
                    member_fingerprint(item.member) if item.member else None,
                )
                for item in operations
            ],
            "manifest_sha256": manifest_sha256,
            "abox_sha256": abox.sha256,
        }
    )
    return DatasetComposition(
        abox,
        ordered,
        snapshot.manifest_sha256,
        manifest_sha256,
        dataset_sha256,
        snapshot.revision,
        operations,
    )


def check_dataset(
    base: ValidationInput,
    snapshot: DatasetSnapshot,
    changes: Sequence[DatasetChange],
    *,
    project_id: str,
    corpus_id: str,
    limits: DatasetLimits = DEFAULT_DATASET_LIMITS,
    bounded_executor: BoundedExecutor,
) -> DatasetCheck:
    """Compose inside the check boundary, then invoke the shared checker once."""
    if base.policy.scope != "corpus":
        raise InvalidRequest(
            "prospective dataset checks require corpus validation scope",
            code="validation.dataset.corpus_scope_required",
        )
    effective_limits = replace(
        limits,
        max_triples=min(limits.max_triples, base.policy.max_triples),
    )
    composition = compose_dataset(
        snapshot,
        changes,
        project_id=project_id,
        corpus_id=corpus_id,
        limits=effective_limits,
        bounded_executor=bounded_executor,
    )
    report = run_check(
        replace(base, abox=composition.abox), bounded_executor=bounded_executor
    )
    return DatasetCheck(
        composition,
        report,
        json_sha256((composition.dataset_sha256, report.report_sha256)),
    )
