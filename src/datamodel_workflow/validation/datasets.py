"""Bounded, draft-only prospective RDF dataset composition and checking."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from multiprocessing.connection import Connection
from typing import Literal

from rdflib import BNode, Graph
from rdflib.term import Node

from ..bounded_execution import disable_network, run_bounded
from ..content_hash import json_sha256
from ..rdf import RdfInput, canonical_rdf_input, parse_rdf, verify_file
from ..text_references import DocumentRef
from .checker import run_check
from .models import ValidationInput, ValidationReport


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
                raise ValueError(f"{name} must be a positive integer")
        if type(self.max_seconds) not in (int, float) or not math.isfinite(
            self.max_seconds
        ) or self.max_seconds <= 0:
            raise ValueError("max_seconds must be finite and positive")


DEFAULT_DATASET_LIMITS = DatasetLimits()


@dataclass(frozen=True)
class DatasetMember:
    member_id: str
    revision: str
    source: DocumentRef
    rdf: RdfInput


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
    abox: RdfInput
    members: tuple[DatasetMember, ...]
    prior_manifest_sha256: str
    manifest_sha256: str
    dataset_sha256: str
    snapshot_revision: str
    changes: tuple[DatasetChange, ...]


@dataclass(frozen=True)
class DatasetCheck:
    composition: DatasetComposition
    report: ValidationReport
    check_sha256: str


def _valid_label(value: str, label: str) -> None:
    if not isinstance(value, str) or not value or value != value.strip() or len(value) > 200:
        raise ValueError(f"{label} must be a nonempty trimmed string of at most 200 characters")
    value.encode("utf-8")


def member_fingerprint(member: DatasetMember) -> str:
    """Bind logical membership, revision, source provenance and exact RDF bytes."""
    _valid_label(member.member_id, "member ID")
    _valid_label(member.revision, "member revision")
    verify_file(member.rdf)
    return json_sha256((member.member_id, member.revision,
                      member.source.model_dump(mode="json"),
                      member.rdf.path, member.rdf.format, member.rdf.sha256))


def dataset_manifest_sha256(members: Sequence[DatasetMember]) -> str:
    by_id = {member.member_id: member for member in members}
    if len(by_id) != len(members):
        raise ValueError("dataset has duplicate member IDs")
    return json_sha256([(member_id, member_fingerprint(by_id[member_id]))
                      for member_id in sorted(by_id)])


def _isolate_blank(node: Node, prefix: str) -> Node:
    return BNode(f"m{prefix}_{node}") if isinstance(node, BNode) else node


def _compose_worker(
    connection: Connection, members: tuple[DatasetMember, ...], max_triples: int,
    max_input_bytes: int,
) -> None:
    disable_network()
    try:
        combined = Graph()
        for member in members:
            graph = parse_rdf(member.rdf, max_triples, max_bytes=max_input_bytes)
            prefix = member_fingerprint(member)

            for subject, predicate, obj in graph:
                combined.add((
                    _isolate_blank(subject, prefix),
                    _isolate_blank(predicate, prefix),
                    _isolate_blank(obj, prefix),
                ))
                if len(combined) > max_triples:
                    raise ValueError(f"prospective dataset exceeds {max_triples} triples")
        connection.send((True, canonical_rdf_input("@dataset/prospective.nt", combined,
                                                   format="nt")))
    except (ValueError, UnicodeError) as error:
        connection.send((False, str(error)[:2000]))
    finally:
        connection.close()


def compose_dataset(
    snapshot: DatasetSnapshot, changes: Sequence[DatasetChange], *,
    project_id: str, corpus_id: str, limits: DatasetLimits = DEFAULT_DATASET_LIMITS,
) -> DatasetComposition:
    """Apply exact member operations to one supplied, immutable reference snapshot."""
    _valid_label(project_id, "project ID")
    _valid_label(corpus_id, "corpus ID")
    _valid_label(snapshot.revision, "snapshot revision")
    if len(snapshot.members) > limits.max_members or len(changes) > limits.max_changes:
        raise ValueError("prospective dataset exceeds member or change limit")
    if len({item.member_id for item in changes}) != len(changes):
        raise ValueError("dataset changes contain duplicate member IDs")
    supplied = (*snapshot.members, *(change.member for change in changes if change.member))
    if sum(len(member.rdf.content) for member in supplied) > limits.max_input_bytes:
        raise ValueError(
            f"prospective dataset exceeds {limits.max_input_bytes} bytes of supplied RDF input"
        )
    for member in supplied:
        if (member.source.project_id != project_id or member.source.corpus_id != corpus_id):
            raise ValueError("dataset member belongs to another project or corpus")
        member_fingerprint(member)
    if snapshot.manifest_sha256 != dataset_manifest_sha256(snapshot.members):
        raise ValueError("reference dataset manifest differs from exact members")
    members = {member.member_id: member for member in snapshot.members}
    operations = tuple(sorted(changes, key=lambda item: item.member_id))
    for change in operations:
        _valid_label(change.member_id, "change member ID")
        old = members.get(change.member_id)
        if change.kind == "add":
            if old is not None or change.expected_member_sha256 is not None or change.member is None:
                raise ValueError("dataset addition needs a new ID and member without old fingerprint")
        elif change.kind in {"replace", "remove"}:
            if old is None or change.expected_member_sha256 != member_fingerprint(old):
                raise ValueError("dataset member changed since the expected reference snapshot")
            if (change.kind == "replace") != (change.member is not None):
                raise ValueError("replacement needs a member; removal must not carry one")
        else:
            raise ValueError("unsupported dataset change")
        if change.member is None:
            members.pop(change.member_id)
        else:
            if change.member.member_id != change.member_id:
                raise ValueError("changed member ID differs from operation ID")
            members[change.member_id] = change.member
    if len(members) > limits.max_members:
        raise ValueError(f"prospective dataset exceeds {limits.max_members} members")
    ordered = tuple(members[key] for key in sorted(members))
    result = run_bounded(_compose_worker, (ordered, limits.max_triples, limits.max_input_bytes),
                         seconds=limits.max_seconds,
                         label="prospective dataset composition")
    if (not isinstance(result, tuple) or len(result) != 2 or result[0] is not True
            or not isinstance(result[1], RdfInput)):
        raise ValueError(str(result[1]) if isinstance(result, tuple) and len(result) == 2
                         else "prospective dataset worker returned an invalid result")
    abox = result[1]
    manifest_sha256 = dataset_manifest_sha256(ordered)
    dataset_sha256 = json_sha256({
        "scope": (project_id, corpus_id), "snapshot_revision": snapshot.revision,
        "prior_manifest_sha256": snapshot.manifest_sha256,
        "changes": [(item.kind, item.member_id, item.expected_member_sha256,
                     member_fingerprint(item.member) if item.member else None)
                    for item in operations],
        "manifest_sha256": manifest_sha256, "abox_sha256": abox.sha256,
    })
    return DatasetComposition(abox, ordered, snapshot.manifest_sha256,
                              manifest_sha256, dataset_sha256, snapshot.revision, operations)


def check_dataset(
    base: ValidationInput, snapshot: DatasetSnapshot, changes: Sequence[DatasetChange], *,
    project_id: str, corpus_id: str, limits: DatasetLimits = DEFAULT_DATASET_LIMITS,
) -> DatasetCheck:
    """Compose inside the check boundary, then invoke the shared checker once."""
    if base.policy.scope != "corpus":
        raise ValueError("prospective dataset checks require corpus validation scope")
    effective_limits = replace(
        limits, max_triples=min(limits.max_triples, base.policy.max_triples),
    )
    composition = compose_dataset(snapshot, changes, project_id=project_id,
                                  corpus_id=corpus_id, limits=effective_limits)
    report = run_check(replace(base, abox=composition.abox))
    return DatasetCheck(composition, report,
                        json_sha256((composition.dataset_sha256, report.report_sha256)))
