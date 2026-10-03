"""Exact publication evidence and resumable, single-commit release protocol."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

import asyncio
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Protocol

from pydantic import TypeAdapter, ValidationError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest
from datamodel_workflow.core.context import SourcePath
from datamodel_workflow.datamodel.validation.models import ValidationInput
from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.datamodel.validation.identity import (
    candidate_tree_identity,
    digest,
    report_identity,
)
from datamodel_workflow.datamodel.validation.models import (
    DatasetCheckReport,
    applicable_cqs,
)

identity = json_sha256


@dataclass(frozen=True)
class PublicationCandidate:
    repository: str
    branch: str
    expected_head: str
    thread_id: str
    draft_item_id: str
    draft_revision: int
    owner_id: str
    project_id: str
    source_files: Mapping[str, bytes]
    imported_hashes: Mapping[str, str]
    outputs: Mapping[str, bytes]
    validation: ValidationInput
    shapes_review_revision: str

    def new_source_paths(self) -> frozenset[str]:
        """Owned candidate sources absent from the exact pinned base manifest."""
        if self.validation.manifest_json is None:
            if self.validation.candidate_owned_paths:
                raise IntegrityViolation(
                    "owned publication sources need a pinned manifest"
                )
            return frozenset()
        manifest = SnapshotManifest.model_validate_json(self.validation.manifest_json)
        pinned = set(manifest.ontology_source_hashes)
        pinned.update(
            artifact.source.path
            for module in manifest.modules
            for artifact in module.artifacts
        )
        created = frozenset(self.validation.candidate_owned_paths) - pinned
        if not created <= self.source_files.keys():
            raise IntegrityViolation(
                "new owned source is absent from publication files"
            )
        return created


@dataclass(frozen=True)
class PublicationEvidence:
    candidate_sha256: str
    acknowledgement_sha256: str
    report: DatasetCheckReport
    file_hashes: Mapping[str, str]
    receipt: bytes


def _validate_publication_files(
    candidate: PublicationCandidate, files: Mapping[str, bytes]
) -> None:
    """Check editable/output layout and unchanged imports before running the checker."""
    if not files:
        raise InvalidRequest(
            "publication needs source files", code="publication.source.required"
        )
    if set(files) & set(candidate.outputs):
        raise InvalidRequest(
            "generated outputs must be separate from editable sources",
            code="publication.output.source_overlap",
        )
    if (
        "publication/receipt.json" in files
        or "publication/receipt.json" in candidate.outputs
    ):
        raise InvalidRequest(
            "publication receipt path is reserved",
            code="publication.receipt.reserved_path",
        )
    if any(not path.startswith("generated/") for path in candidate.outputs):
        raise InvalidRequest(
            "generated output paths must stay in generated/",
            code="publication.output.invalid_path",
        )
    if not candidate.expected_head or not candidate.shapes_review_revision:
        raise InvalidRequest(
            "expected head and reviewed shape revision are required",
            code="publication.review.pins_required",
        )
    for path, content in files.items():
        try:
            TypeAdapter(SourcePath).validate_python(path)
        except ValidationError:
            raise InvalidRequest(
                "invalid publication source path",
                code="publication.source.invalid_path",
            ) from None
        if not content:
            raise InvalidRequest(
                f"invalid source path or empty content: {path}",
                code="publication.source.empty_content",
            )
    for path, expected in candidate.imported_hashes.items():
        if path not in files or digest(files[path]) != expected:
            raise IntegrityViolation(f"imported module changed: {path}")


def _checked_publication_tree(
    candidate: PublicationCandidate,
    files: Mapping[str, bytes],
) -> tuple[str, Mapping[str, str]]:
    """Bind every checked source byte and pinned linked dependency to the source tree."""
    checked = {item.path: item.content for item in candidate.validation.modules}
    checked.update(
        {
            item.path: item.content
            for item in candidate.validation.cq_catalogues.values()
        }
    )
    checked.update(
        {
            item.path: item.content
            for item in candidate.validation.candidate_shape_modules
        }
    )
    if candidate.validation.shapes is not None:
        # Combined shapes may be a generated check input, while individual shape
        # modules remain the editable source files.
        shape = candidate.validation.shapes
        if shape.path in files:
            checked[shape.path] = shape.content
    with stored_data_errors():
        report_identity(candidate.validation)
        manifest = (
            SnapshotManifest.model_validate_json(candidate.validation.manifest_json)
            if candidate.validation.manifest_json is not None
            else None
        )
    linked_hashes = manifest.linked_source_hashes if manifest is not None else {}
    for path, content in checked.items():
        if path not in linked_hashes and (path not in files or files[path] != content):
            raise IntegrityViolation(f"checked source differs from publication: {path}")
    source_hash = candidate_tree_identity(
        {
            **{path: digest(content) for path, content in files.items()},
            **linked_hashes,
        }
    )
    return source_hash, linked_hashes


def _require_publishable_report(
    candidate: PublicationCandidate, report: DatasetCheckReport
) -> None:
    """Require successful reviewed outcomes for current and regression samples."""
    if report.blocking or any(
        getattr(report, name).status != "passed"
        for name in ("syntax", "vocabulary", "shape_syntax", "shacl", "catalogue")
    ):
        failures = [
            name
            for name in (
                "syntax",
                "vocabulary",
                "shape_syntax",
                "shacl",
                "catalogue",
                "robot",
            )
            if getattr(report, name).status in {"failed", "unavailable"}
        ]
        failures += [
            f"cq:{cq.cq_id}"
            for cq in report.cqs
            if cq.execution.status in {"failed", "unavailable"}
            or cq.comparison.status in {"failed", "unavailable"}
        ]
        failures += [
            f"regression:{item.fixture_id}"
            for item in report.regressions
            if item.shacl.status in {"failed", "unavailable"}
        ]
        raise InvalidRequest(
            "publication checks failed: " + ", ".join(failures),
            code="publication.checks.failed",
        )
    applicable_ids = {cq.cq_id for cq in applicable_cqs(candidate.validation)}
    if any(
        cq.execution.status != "passed" or cq.comparison.status != "passed"
        for cq in report.cqs
        if cq.cq_id in applicable_ids
    ):
        raise InvalidRequest(
            "all published CQ expected answers need explicit review",
            code="publication.cq.review_required",
        )
    if any(
        item.shacl.status != "passed"
        or any(
            cq.execution.status != "passed" or cq.comparison.status != "passed"
            for cq in item.cqs
        )
        for item in report.regressions
    ):
        raise InvalidRequest(
            "reviewed regression example failed or is unassessed",
            code="publication.regression.review_required",
        )


def check_candidate(
    candidate: PublicationCandidate,
    *,
    bounded_executor: BoundedExecutor,
) -> PublicationEvidence:
    """Run the shared checker on the final bytes, then bind its report and outputs."""
    files = dict(candidate.source_files)
    _validate_publication_files(candidate, files)
    source_hash, linked_hashes = _checked_publication_tree(candidate, files)
    if (
        not candidate.validation.policy.require_reviewed
        or not candidate.validation.policy.require_shapes
    ):
        raise InvalidRequest(
            "publication requires reviewed CQ and shape checks",
            code="publication.review.policy_required",
        )
    report = run_check(candidate.validation, bounded_executor=bounded_executor)
    if candidate.validation.candidate_tree_sha256 != source_hash:
        raise IntegrityViolation(
            "checked source-tree identity differs from publication"
        )
    _require_publishable_report(candidate, report)
    all_files = {**files, **candidate.outputs}
    hashes = {path: digest(content) for path, content in sorted(all_files.items())}
    candidate_hash = identity(
        {
            "sources": source_hash,
            "outputs": hashes,
            "report": report.report_sha256,
            "shape_review": candidate.shapes_review_revision,
        }
    )
    acknowledgement = identity(
        {
            "candidate": candidate_hash,
            "head": candidate.expected_head,
            "owner": candidate.owner_id,
            "thread": candidate.thread_id,
            "draft": [candidate.draft_item_id, candidate.draft_revision],
        }
    )
    receipt = json.dumps(
        {
            "schema_version": 1,
            "source_sha256": source_hash,
            "candidate_sha256": candidate_hash,
            "report_sha256": report.report_sha256,
            **(
                {
                    "current_sample_expectations": {
                        cq_id: asdict(answer)
                        for cq_id, answer in sorted(
                            candidate.validation.current_sample_expectations.items()
                        )
                    }
                }
                if candidate.validation.current_sample_expectations is not None
                else {}
            ),
            "input_hashes": report.input_hashes,
            "linked_dependency_hashes": linked_hashes,
            "tool_versions": report.tool_versions,
            "checks": {
                **{
                    name: getattr(report, name).status
                    for name in (
                        "syntax",
                        "vocabulary",
                        "shape_syntax",
                        "shacl",
                        "catalogue",
                        "robot",
                    )
                },
                "cqs": {
                    item.cq_id: {
                        "execution": item.execution.status,
                        "comparison": item.comparison.status,
                    }
                    for item in report.cqs
                },
                "regressions": {
                    item.fixture_id: {
                        "shacl": item.shacl.status,
                        "cqs": {
                            cq.cq_id: {
                                "execution": cq.execution.status,
                                "comparison": cq.comparison.status,
                            }
                            for cq in item.cqs
                        },
                    }
                    for item in report.regressions
                },
            },
            "file_hashes": hashes,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return PublicationEvidence(candidate_hash, acknowledgement, report, hashes, receipt)


class GitPublisher(Protocol):
    def head(self, repository: str, branch: str) -> str: ...
    def commit(
        self,
        candidate: PublicationCandidate,
        files: Mapping[str, bytes],
        commit_time: str,
    ) -> str: ...
    def advance(self, repository: str, branch: str, commit: str) -> None: ...
    def tag(self, repository: str, tag: str) -> str | None: ...
    def create_tag(self, repository: str, tag: str, commit: str) -> None: ...


class PublicationOperations(Protocol):
    async def begin(
        self, operation_id: str, payload: Mapping[str, str]
    ) -> Mapping[str, str]: ...
    async def record_commit(self, operation_id: str, commit: str) -> None: ...
    async def record_tag(self, operation_id: str) -> None: ...
    async def record_latest(self, operation_id: str) -> None: ...


async def publish(
    candidate: PublicationCandidate,
    acknowledgement_sha256: str,
    *,
    operation_id: str,
    tag: str,
    version: str,
    git: GitPublisher,
    operations: PublicationOperations,
    bounded_executor: BoundedExecutor,
) -> str:
    """Persist each externally visible step; retry the same operation after failure."""
    fresh = await asyncio.to_thread(
        check_candidate, candidate, bounded_executor=bounded_executor
    )
    if fresh.acknowledgement_sha256 != acknowledgement_sha256:
        raise InvalidRequest(
            "publication acknowledgement is stale",
            code="publication.acknowledgement.stale",
        )
    payload = {
        "candidate": fresh.candidate_sha256,
        "acknowledgement": fresh.acknowledgement_sha256,
        "owner": candidate.owner_id,
        "project": candidate.project_id,
        "thread": candidate.thread_id,
        "draft": candidate.draft_item_id,
        "draft_revision": str(candidate.draft_revision),
        "head": candidate.expected_head,
        "repository": candidate.repository,
        "branch": candidate.branch,
        "tag": tag,
        "version": version,
    }
    operation = await operations.begin(operation_id, payload)
    commit = operation.get("commit")
    head = await asyncio.to_thread(git.head, candidate.repository, candidate.branch)
    existing_tag = await asyncio.to_thread(git.tag, candidate.repository, tag)
    if existing_tag is not None and existing_tag != commit:
        raise InvalidRequest(
            "version tag already belongs to another commit",
            code="publication.tag.commit_conflict",
        )
    if commit is None:
        if head != candidate.expected_head:
            raise InvalidRequest(
                "branch moved since publication review",
                code="publication.branch.head_changed",
            )
        files = {
            **{
                path: content
                for path, content in candidate.source_files.items()
                if path not in candidate.imported_hashes
            },
            **candidate.outputs,
            "publication/receipt.json": fresh.receipt,
        }
        commit = await asyncio.to_thread(
            git.commit, candidate, files, str(operation["commit_time"])
        )
        await operations.record_commit(operation_id, commit)
    if head == candidate.expected_head:
        await asyncio.to_thread(
            git.advance, candidate.repository, candidate.branch, commit
        )
    elif head != commit and existing_tag != commit:
        raise InvalidRequest(
            "branch moved since publication review",
            code="publication.branch.head_changed",
        )
    existing_tag = await asyncio.to_thread(git.tag, candidate.repository, tag)
    if existing_tag is None:
        await asyncio.to_thread(git.create_tag, candidate.repository, tag, commit)
    elif existing_tag != commit:
        raise InvalidRequest(
            "version tag points to another commit",
            code="publication.tag.commit_conflict",
        )
    await operations.record_tag(operation_id)
    await operations.record_latest(operation_id)
    return commit
