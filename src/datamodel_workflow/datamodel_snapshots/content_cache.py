"""Shared Mongo storage for immutable source bytes and snapshot manifests.

The caller supplies collections from the application's configured database. Mongo's
unique ``_id`` makes each immutable write atomic and safe across API and workers.
"""

from __future__ import annotations

import hashlib
from typing import Any

from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError

from .models import PinnedSource, SnapshotManifest, git_blob_sha


class SnapshotIntegrityError(ValueError):
    """Stored content or identity disagrees with its address."""


def _blob_key(repository: str, commit_sha: str, path: str) -> str:
    return f"{repository}@{commit_sha}:{path}"


def _ref_key(repository: str, ref_type: str, ref_name: str) -> str:
    return f"{repository}:{ref_type}:{ref_name}"


class MongoSnapshotCache:
    """Injected Mongo collections; no connection or environment bootstrap here."""

    def __init__(self, *, refs: Any, blobs: Any, manifests: Any) -> None:
        self.refs = refs
        self.blobs = blobs
        self.manifests = manifests

    def get_ref(self, repository: str, ref_type: str, ref_name: str) -> dict[str, Any] | None:
        document: dict[str, Any] | None = self.refs.find_one(
            {"_id": _ref_key(repository, ref_type, ref_name)}
        )
        return document

    def ensure_ref(self, repository: str, ref_type: str, ref_name: str) -> dict[str, Any]:
        """Create a generation marker before HTTP so an invalidation cannot be lost."""
        key = _ref_key(repository, ref_type, ref_name)
        try:
            self.refs.insert_one({
                "_id": key, "repository": repository, "generation": 0,
                "invalidated": False,
            })
        except DuplicateKeyError:
            pass
        document = self.get_ref(repository, ref_type, ref_name)
        if document is None:
            raise SnapshotIntegrityError("Git ref marker disappeared")
        return document

    def put_ref(
        self, repository: str, ref_type: str, ref_name: str, *,
        commit_sha: str, etag: str | None, generation: int,
    ) -> bool:
        """Only publish a lookup if no invalidation raced with its HTTP request."""
        key = _ref_key(repository, ref_type, ref_name)
        prior = self.refs.find_one({"_id": key})
        values = {"commit_sha": commit_sha, "etag": etag, "invalidated": False}
        if generation == 0 and prior is None:
            try:
                self.refs.insert_one({
                    "_id": key, "repository": repository, "generation": 0,
                    "first_commit_sha": commit_sha, **values,
                })
                return True
            except DuplicateKeyError:
                return False
        if prior is not None and "first_commit_sha" not in prior:
            result = self.refs.update_one(
                {"_id": key, "generation": generation,
                 "first_commit_sha": {"$exists": False}},
                {"$set": {"first_commit_sha": commit_sha, **values},
                 "$inc": {"generation": 1}},
            )
            if result.matched_count:
                return True
        result = self.refs.update_one(
            {"_id": key, "generation": generation},
            {"$set": values, "$inc": {"generation": 1}},
        )
        return bool(result.matched_count)

    def invalidate(
        self, repository: str, *, ref_type: str | None = None,
        ref_name: str | None = None,
    ) -> None:
        """Webhook/local-write invalidation. Repeated deliveries are harmless."""
        if (ref_type is None) != (ref_name is None):
            raise ValueError("ref_type and ref_name must be supplied together")
        if ref_type is not None and ref_name is not None:
            selector: dict[str, Any] = {"_id": _ref_key(repository, ref_type, ref_name)}
        else:
            selector = {"repository": repository}
        self.refs.update_many(
            selector, {"$inc": {"generation": 1}, "$set": {"invalidated": True}}
        )

    def put_source(self, source: PinnedSource) -> None:
        blob_sha = git_blob_sha(source.content)
        if source.expected_blob_sha is not None and source.expected_blob_sha != blob_sha:
            raise SnapshotIntegrityError(f"Git blob hash mismatch for {source.path}")
        document = {
            "_id": _blob_key(source.repository, source.commit_sha, source.path),
            "repository": source.repository, "commit_sha": source.commit_sha,
            "path": source.path, "content": source.content,
            "sha256": hashlib.sha256(source.content).hexdigest(), "blob_sha": blob_sha,
        }
        try:
            self.blobs.insert_one(document)
        except DuplicateKeyError:
            stored = self.get_source(source.repository, source.commit_sha, source.path)
            if stored is None or stored.content != source.content:
                raise SnapshotIntegrityError(f"Conflicting immutable bytes for {source.path}") from None

    def get_source(self, repository: str, commit_sha: str, path: str) -> PinnedSource | None:
        document = self.blobs.find_one({"_id": _blob_key(repository, commit_sha, path)})
        if document is None:
            return None
        content = document["content"]
        if not isinstance(content, bytes):
            raise SnapshotIntegrityError(f"Stored source is not bytes: {path}")
        if hashlib.sha256(content).hexdigest() != document["sha256"] or git_blob_sha(content) != document["blob_sha"]:
            raise SnapshotIntegrityError(f"Stored source hash mismatch: {path}")
        if (document["repository"], document["commit_sha"], document["path"]) != (repository, commit_sha, path):
            raise SnapshotIntegrityError(f"Stored source address mismatch: {path}")
        return PinnedSource(
            repository=repository, commit_sha=commit_sha, path=path,
            content=content, expected_blob_sha=document["blob_sha"],
        )

    def put_linked_blob(self, content: bytes) -> str:
        """Store an immutable HTTP RDF representation in the existing blob collection."""
        sha256 = hashlib.sha256(content).hexdigest()
        key = f"linked-data:{sha256}"
        try:
            self.blobs.insert_one({"_id": key, "content": content, "sha256": sha256})
        except DuplicateKeyError:
            if self.get_linked_blob(sha256) != content:
                raise SnapshotIntegrityError("Conflicting linked-data bytes") from None
        return sha256

    def get_linked_blob(self, sha256: str) -> bytes | None:
        document = self.blobs.find_one({"_id": f"linked-data:{sha256}"})
        if document is None:
            return None
        content = document.get("content")
        if (not isinstance(content, bytes) or document.get("sha256") != sha256
                or hashlib.sha256(content).hexdigest() != sha256):
            raise SnapshotIntegrityError("Stored linked-data hash mismatch")
        return content

    def get_recent_discovery(self, key: str) -> str | None:
        """Return an immutable current-time-bucket pointer, if populated."""
        document = self.refs.find_one({"_id": f"linked-discovery:{key}"})
        return document["closure_sha256"] if document is not None else None

    def put_recent_discovery(self, key: str, closure_sha256: str) -> None:
        try:
            self.refs.insert_one({"_id": f"linked-discovery:{key}",
                                  "closure_sha256": closure_sha256})
        except DuplicateKeyError:
            pass

    def put_manifest(self, manifest: SnapshotManifest) -> None:
        """Publish manifest only after every referenced source was stored."""
        for module in manifest.modules:
            for item in (module.tbox, *(artifact.source for artifact in module.artifacts)):
                stored = self.get_source(item.repository, item.commit_sha, item.path)
                if stored is None or hashlib.sha256(stored.content).hexdigest() != item.sha256 or stored.expected_blob_sha != item.blob_sha:
                    raise SnapshotIntegrityError(f"Missing or invalid manifest source: {item.path}")
        if manifest.linked_data is not None:
            for document in manifest.linked_data.documents:
                for sha256 in (document.raw_sha256, document.canonical_sha256):
                    if self.get_linked_blob(sha256) is None:
                        raise SnapshotIntegrityError(f"Missing linked-data blob: {document.final_url}")
        payload = manifest.model_dump_json()
        try:
            self.manifests.insert_one({"_id": manifest.closure_sha256, "manifest": payload})
        except DuplicateKeyError:
            if self.get_manifest(manifest.closure_sha256) != manifest:
                raise SnapshotIntegrityError("Conflicting immutable manifest") from None

    def get_manifest(self, closure_sha256: str) -> SnapshotManifest | None:
        document = self.manifests.find_one({"_id": closure_sha256})
        if document is None:
            return None
        try:
            manifest = SnapshotManifest.model_validate_json(document["manifest"])
        except (KeyError, TypeError, ValidationError) as error:
            raise SnapshotIntegrityError("Stored manifest is malformed") from error
        if manifest.closure_sha256 != closure_sha256:
            raise SnapshotIntegrityError("Stored manifest hash mismatch")
        return manifest
