"""Exact publication evidence and resumable, single-commit release protocol."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Protocol

from pydantic import TypeAdapter

from ..content_hash import json_sha256
from ..datamodel_snapshots.models import SnapshotManifest
from ..projects.context import SourcePath
from ..validation import ValidationInput, run_check
from ..validation.identity import candidate_tree_identity, digest
from ..validation.models import ValidationReport, applicable_cqs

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
                raise ValueError("owned publication sources need a pinned manifest")
            return frozenset()
        manifest = SnapshotManifest.model_validate_json(self.validation.manifest_json)
        pinned = set(manifest.ontology_source_hashes)
        pinned.update(artifact.source.path for module in manifest.modules
                      for artifact in module.artifacts)
        created = frozenset(self.validation.candidate_owned_paths) - pinned
        if not created <= self.source_files.keys():
            raise ValueError("new owned source is absent from publication files")
        return created


@dataclass(frozen=True)
class PublicationEvidence:
    candidate_sha256: str
    acknowledgement_sha256: str
    report: ValidationReport
    file_hashes: Mapping[str, str]
    receipt: bytes


def check_candidate(candidate: PublicationCandidate) -> PublicationEvidence:
    """Run the shared checker on the final bytes, then bind its report and outputs."""
    files = dict(candidate.source_files)
    if not files:
        raise ValueError("publication needs source files")
    if set(files) & set(candidate.outputs):
        raise ValueError("generated outputs must be separate from editable sources")
    if "publication/receipt.json" in files or "publication/receipt.json" in candidate.outputs:
        raise ValueError("publication receipt path is reserved")
    if any(not path.startswith("generated/") for path in candidate.outputs):
        raise ValueError("generated output paths must stay in generated/")
    if not candidate.expected_head or not candidate.shapes_review_revision:
        raise ValueError("expected head and reviewed shape revision are required")
    for path, content in files.items():
        try:
            TypeAdapter(SourcePath).validate_python(path)
        except ValueError as exc:
            raise ValueError(f"invalid publication source path: {path}") from exc
        if not content:
            raise ValueError(f"invalid source path or empty content: {path}")
    for path, expected in candidate.imported_hashes.items():
        if path not in files or digest(files[path]) != expected:
            raise ValueError(f"imported module changed: {path}")
    checked = {item.path: item.content for item in candidate.validation.modules}
    checked.update({item.path: item.content
                    for item in candidate.validation.cq_catalogues.values()})
    checked.update({item.path: item.content
                    for item in candidate.validation.candidate_shape_modules})
    if candidate.validation.shapes is not None:
        # Combined shapes may be a generated check input, while individual shape
        # modules remain the editable source files.
        shape = candidate.validation.shapes
        if shape.path in files:
            checked[shape.path] = shape.content
    manifest = (SnapshotManifest.model_validate_json(candidate.validation.manifest_json)
                if candidate.validation.manifest_json is not None else None)
    linked_hashes = manifest.linked_source_hashes if manifest is not None else {}
    for path, content in checked.items():
        if path not in linked_hashes and (path not in files or files[path] != content):
            raise ValueError(f"checked source differs from publication: {path}")
    source_hash = candidate_tree_identity({
        **{path: digest(content) for path, content in files.items()}, **linked_hashes,
    })
    if not candidate.validation.policy.require_reviewed or not candidate.validation.policy.require_shapes:
        raise ValueError("publication requires reviewed CQ and shape checks")
    report = run_check(candidate.validation)
    if candidate.validation.candidate_tree_sha256 != source_hash:
        raise ValueError("checked source-tree identity differs from publication")
    if report.blocking or any(getattr(report, name).status != "passed"
                              for name in ("syntax", "vocabulary", "shape_syntax",
                                           "shacl", "catalogue")):
        failures = [name for name in ("syntax", "vocabulary", "shape_syntax", "shacl",
                                      "catalogue", "robot")
                    if getattr(report, name).status in {"failed", "unavailable"}]
        failures += [f"cq:{cq.cq_id}" for cq in report.cqs
                     if cq.execution.status in {"failed", "unavailable"}
                     or cq.comparison.status in {"failed", "unavailable"}]
        failures += [f"regression:{item.fixture_id}" for item in report.regressions
                     if item.shacl.status in {"failed", "unavailable"}]
        raise ValueError("publication checks failed: " + ", ".join(failures))
    applicable_ids = {cq.cq_id for cq in applicable_cqs(candidate.validation)}
    if any(cq.execution.status != "passed" or cq.comparison.status != "passed"
           for cq in report.cqs if cq.cq_id in applicable_ids):
        raise ValueError("all published CQ expected answers need explicit review")
    if any(item.shacl.status != "passed" or any(
        cq.execution.status != "passed" or cq.comparison.status != "passed"
        for cq in item.cqs) for item in report.regressions):
        raise ValueError("reviewed regression example failed or is unassessed")
    all_files = {**files, **candidate.outputs}
    hashes = {path: digest(content) for path, content in sorted(all_files.items())}
    candidate_hash = identity({"sources": source_hash, "outputs": hashes,
                               "report": report.report_sha256,
                               "shape_review": candidate.shapes_review_revision})
    acknowledgement = identity({"candidate": candidate_hash,
                                "head": candidate.expected_head,
                                "owner": candidate.owner_id,
                                "thread": candidate.thread_id,
                                "draft": [candidate.draft_item_id, candidate.draft_revision]})
    receipt = json.dumps({"schema_version": 1, "source_sha256": source_hash,
                          "candidate_sha256": candidate_hash,
                          "report_sha256": report.report_sha256,
                          **({"current_sample_expectations": {
                              cq_id: asdict(answer) for cq_id, answer in sorted(
                                  candidate.validation.current_sample_expectations.items())
                          }} if candidate.validation.current_sample_expectations is not None else {}),
                          "input_hashes": report.input_hashes,
                          "linked_dependency_hashes": linked_hashes,
                          "tool_versions": report.tool_versions,
                          "checks": {
                              **{name: getattr(report, name).status for name in
                                 ("syntax", "vocabulary", "shape_syntax", "shacl",
                                  "catalogue", "robot")},
                              "cqs": {item.cq_id: {"execution": item.execution.status,
                                                    "comparison": item.comparison.status}
                                      for item in report.cqs},
                              "regressions": {item.fixture_id: {
                                  "shacl": item.shacl.status,
                                  "cqs": {cq.cq_id: {
                                      "execution": cq.execution.status,
                                      "comparison": cq.comparison.status}
                                      for cq in item.cqs}}
                                              for item in report.regressions},
                          },
                          "file_hashes": hashes}, sort_keys=True, separators=(",", ":")).encode()
    return PublicationEvidence(candidate_hash, acknowledgement, report, hashes, receipt)


class GitPublisher(Protocol):
    def head(self, repository: str, branch: str) -> str: ...
    def commit(self, candidate: PublicationCandidate, files: Mapping[str, bytes],
               commit_time: str) -> str: ...
    def advance(self, repository: str, branch: str, commit: str) -> None: ...
    def tag(self, repository: str, tag: str) -> str | None: ...
    def create_tag(self, repository: str, tag: str, commit: str) -> None: ...


class PublicationOperations(Protocol):
    async def begin(self, operation_id: str, payload: Mapping[str, str]) -> Mapping[str, str]: ...
    async def record_commit(self, operation_id: str, commit: str) -> None: ...
    async def record_tag(self, operation_id: str) -> None: ...
    async def record_latest(self, operation_id: str) -> None: ...


async def publish(candidate: PublicationCandidate, acknowledgement_sha256: str, *,
                  operation_id: str, tag: str, version: str,
                  git: GitPublisher, operations: PublicationOperations) -> str:
    """Persist each externally visible step; retry the same operation after failure."""
    fresh = await asyncio.to_thread(check_candidate, candidate)
    if fresh.acknowledgement_sha256 != acknowledgement_sha256:
        raise ValueError("publication acknowledgement is stale")
    payload = {"candidate": fresh.candidate_sha256,
               "acknowledgement": fresh.acknowledgement_sha256,
               "owner": candidate.owner_id, "project": candidate.project_id,
               "thread": candidate.thread_id, "draft": candidate.draft_item_id,
               "draft_revision": str(candidate.draft_revision),
               "head": candidate.expected_head,
               "repository": candidate.repository, "branch": candidate.branch,
               "tag": tag, "version": version}
    operation = await operations.begin(operation_id, payload)
    commit = operation.get("commit")
    head = await asyncio.to_thread(git.head, candidate.repository, candidate.branch)
    existing_tag = await asyncio.to_thread(git.tag, candidate.repository, tag)
    if existing_tag is not None and existing_tag != commit:
        raise ValueError("version tag already belongs to another commit")
    if commit is None:
        if head != candidate.expected_head:
            raise ValueError("branch moved since publication review")
        files = {**{path: content for path, content in candidate.source_files.items()
                    if path not in candidate.imported_hashes}, **candidate.outputs,
                 "publication/receipt.json": fresh.receipt}
        commit = await asyncio.to_thread(git.commit, candidate, files,
                                         str(operation["commit_time"]))
        await operations.record_commit(operation_id, commit)
    if head == candidate.expected_head:
        await asyncio.to_thread(git.advance, candidate.repository, candidate.branch, commit)
    elif head != commit and existing_tag != commit:
        raise ValueError("branch moved since publication review")
    existing_tag = await asyncio.to_thread(git.tag, candidate.repository, tag)
    if existing_tag is None:
        await asyncio.to_thread(git.create_tag, candidate.repository, tag, commit)
    elif existing_tag != commit:
        raise ValueError("version tag points to another commit")
    await operations.record_tag(operation_id)
    await operations.record_latest(operation_id)
    return commit
