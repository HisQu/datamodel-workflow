"""Verify GitHub refs and bytes before supplying the pure snapshot builder."""

from __future__ import annotations

import base64
import binascii
import re
from dataclasses import dataclass
from datetime import datetime, UTC
from typing import Any, Literal, Protocol
from collections.abc import Callable, Mapping
from urllib.parse import quote

import requests

from .content_cache import MongoSnapshotCache, SnapshotIntegrityError
from datamodel_workflow.core.context import RefType
from datamodel_workflow.core.errors import stored_data_errors
from .errors import (
    SnapshotSourceError as SnapshotSourceError,
    StaleSnapshotError as StaleSnapshotError,
    MovedTagError as MovedTagError,
)
from .models import PinnedSource, git_blob_sha

Freshness = Literal["verified", "stale"]


class ResponseLike(Protocol):
    @property
    def status_code(self) -> int: ...

    @property
    def headers(self) -> Mapping[str, str]: ...

    def json(self) -> Any: ...
    def raise_for_status(self) -> None: ...


GetRequest = Callable[[str, Mapping[str, str]], ResponseLike]


@dataclass(frozen=True)
class ResolvedRef:
    repository: str
    ref_type: RefType
    ref_name: str
    commit_sha: str
    freshness: Freshness
    ref_moved: bool = False


@dataclass(frozen=True)
class ResolvedFile:
    source: PinnedSource
    ref: ResolvedRef

    @property
    def freshness(self) -> Freshness:
        return self.ref.freshness

    @property
    def ref_moved(self) -> bool:
        return self.ref.ref_moved


@dataclass(frozen=True)
class PinnedDirectoryFile:
    name: str
    path: str
    blob_sha: str


def _sha(value: object, context: str) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{40}", value) is None:
        raise ValueError(f"Invalid Git commit/blob SHA in {context}")
    return value


def _response_sha(value: object, context: str) -> str:
    """Classify an invalid upstream hash separately from caller SHA parsing."""
    try:
        return _sha(value, context)
    except ValueError as error:
        raise SnapshotSourceError(
            "The source returned an invalid Git hash.",
            code="snapshot.source.sha_invalid",
        ) from error


def _url(repository: str, endpoint: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or any(
        part in {".", ".."} for part in repository.split("/")
    ):
        raise ValueError("repository must be owner/repo")
    return f"https://api.github.com/repos/{repository}/{endpoint}"


def _git_object(payload: object, context: str) -> tuple[str, str]:
    if not isinstance(payload, Mapping) or not isinstance(
        payload.get("object"), Mapping
    ):
        raise SnapshotSourceError(
            f"Missing Git object in {context}", code="snapshot.source.object_missing"
        )
    obj = payload["object"]
    object_type = obj.get("type")
    if not isinstance(object_type, str):
        raise SnapshotSourceError(
            f"Missing Git object type in {context}",
            code="snapshot.source.object_type_missing",
        )
    return _response_sha(obj.get("sha"), context), object_type


class SnapshotSource:
    """Injected, uncached authenticated GET plus shared immutable Mongo storage.

    The request callback is the application's existing GitHub read-auth boundary.
    It must not use requests-cache for mutable ref lookups.
    """

    def __init__(self, cache: MongoSnapshotCache, request: GetRequest) -> None:
        self.cache = cache
        self.request = request

    def _get(self, url: str, *, etag: str | None = None) -> ResponseLike:
        headers = {"Accept": "application/vnd.github+json"}
        if etag:
            headers["If-None-Match"] = etag
        return self.request(url, headers)

    def _tag_commit(self, repository: str, object_sha: str, object_type: str) -> str:
        seen: set[str] = set()
        while object_type == "tag":
            if object_sha in seen or len(seen) >= 16:
                raise SnapshotSourceError(
                    "Cyclic or excessive annotated tag chain",
                    code="snapshot.source.tag_chain_invalid",
                )
            seen.add(object_sha)
            response = self._get(_url(repository, f"git/tags/{object_sha}"))
            response.raise_for_status()
            object_sha, object_type = _git_object(response.json(), "annotated tag")
        if object_type != "commit":
            raise SnapshotSourceError(
                f"Git ref points to {object_type}, not a commit",
                code="snapshot.source.commit_required",
            )
        return object_sha

    def _response_commit(
        self,
        repository: str,
        ref_type: RefType,
        ref_name: str,
        response: ResponseLike,
        prior: Mapping[str, Any],
        etag: str | None,
    ) -> tuple[str, str | None]:
        """Verify a conditional ref response or the explicitly requested commit."""
        if response.status_code == 304:
            if not etag:
                raise SnapshotSourceError(
                    "Unexpected 304 without a valid ref ETag",
                    code="snapshot.source.conditional_response_invalid",
                )
            with stored_data_errors():
                return _sha(prior["commit_sha"], "cached ref"), etag
        response.raise_for_status()
        payload = response.json()
        if ref_type == "commit":
            if not isinstance(payload, Mapping):
                raise SnapshotSourceError(
                    "Invalid Git commit response",
                    code="snapshot.source.commit_response_invalid",
                )
            commit_sha = _response_sha(payload.get("sha"), "Git commit")
            if commit_sha != ref_name:
                raise SnapshotSourceError(
                    "Git commit response differs from requested SHA",
                    code="snapshot.source.commit_mismatch",
                )
        else:
            object_sha, object_type = _git_object(payload, "Git ref")
            commit_sha = self._tag_commit(repository, object_sha, object_type)
        return commit_sha, response.headers.get("ETag")

    def resolve_ref(
        self,
        repository: str,
        ref_type: RefType,
        ref_name: str,
        *,
        allow_stale: bool = False,
    ) -> ResolvedRef:
        if (
            ref_type not in {"branch", "tag", "commit"}
            or not ref_name
            or ref_name != ref_name.strip()
        ):
            raise ValueError("Invalid Git ref selector")
        if ref_type == "commit":
            _sha(ref_name, "commit selector")
            immutable = self.cache.get_ref(repository, ref_type, ref_name)
            if immutable and immutable.get("commit_sha") == ref_name:
                return ResolvedRef(repository, ref_type, ref_name, ref_name, "verified")
        endpoint = (
            f"git/commits/{ref_name}"
            if ref_type == "commit"
            else f"git/ref/{'heads' if ref_type == 'branch' else 'tags'}/{quote(ref_name, safe='/')}"
        )
        url = _url(repository, endpoint)
        for _ in range(4):
            prior = self.cache.ensure_ref(repository, ref_type, ref_name)
            generation = int(prior["generation"])
            etag = prior.get("etag") if prior and not prior.get("invalidated") else None
            try:
                response = self._get(url, etag=etag)
            except (requests.RequestException, OSError, TimeoutError) as error:
                if allow_stale and prior.get("commit_sha"):
                    return ResolvedRef(
                        repository,
                        ref_type,
                        ref_name,
                        prior["commit_sha"],
                        "stale",
                        ref_type == "tag"
                        and prior["commit_sha"] != prior["first_commit_sha"],
                    )
                raise StaleSnapshotError(
                    f"Cannot verify current {ref_type} {repository}:{ref_name}",
                    code="snapshot.source.freshness_unverified",
                ) from error
            if (
                (response.status_code == 429 or response.status_code >= 500)
                and allow_stale
                and prior.get("commit_sha")
            ):
                return ResolvedRef(
                    repository,
                    ref_type,
                    ref_name,
                    prior["commit_sha"],
                    "stale",
                    ref_type == "tag"
                    and prior["commit_sha"] != prior["first_commit_sha"],
                )
            commit_sha, response_etag = self._response_commit(
                repository,
                ref_type,
                ref_name,
                response,
                prior,
                etag,
            )
            if self.cache.put_ref(
                repository,
                ref_type,
                ref_name,
                commit_sha=commit_sha,
                etag=response_etag,
                generation=generation,
            ):
                current = self.cache.get_ref(repository, ref_type, ref_name)
                if current is None:
                    raise SnapshotIntegrityError("Stored Git ref disappeared")
                return ResolvedRef(
                    repository,
                    ref_type,
                    ref_name,
                    commit_sha,
                    "verified",
                    ref_type == "tag" and commit_sha != current["first_commit_sha"],
                )
        raise SnapshotSourceError(
            f"Ref {repository}:{ref_name} changed during resolution",
            code="snapshot.source.ref_changed",
        )

    def read_pinned_file(
        self, repository: str, commit_sha: str, path: str
    ) -> PinnedSource:
        _sha(commit_sha, "pinned file")
        # Validate the repository and path before either cache access or URL creation.
        PinnedSource(
            repository=repository, commit_sha=commit_sha, path=path, content=b""
        )
        cached = self.cache.get_source(repository, commit_sha, path)
        if cached is not None:
            return cached
        # GitHub's contents response supplies the tree's blob SHA at the exact
        # full commit. Verify it against the decoded bytes before caching.
        response = self._get(
            _url(repository, f"contents/{quote(path, safe='/')}?ref={commit_sha}")
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, Mapping):
            raise SnapshotSourceError(
                f"Invalid GitHub contents response for {path}",
                code="snapshot.source.file_response_invalid",
            )
        if payload.get("type") != "file" or payload.get("encoding") != "base64":
            raise SnapshotSourceError(
                f"Unsupported GitHub contents response for {path}",
                code="snapshot.source.file_encoding_unsupported",
            )
        try:
            encoded = payload["content"]
            if not isinstance(encoded, str):
                raise ValueError("content must be a string")
            content = base64.b64decode(
                encoded.replace("\n", "").replace("\r", ""), validate=True
            )
        except (KeyError, ValueError, binascii.Error) as error:
            raise SnapshotSourceError(
                f"Invalid base64 file response for {path}",
                code="snapshot.source.file_encoding_invalid",
            ) from error
        blob_sha = _response_sha(payload.get("sha"), f"file {path}")
        if git_blob_sha(content) != blob_sha:
            raise SnapshotIntegrityError(f"Git blob hash mismatch for {path}")
        source = PinnedSource(
            repository=repository,
            commit_sha=commit_sha,
            path=path,
            content=content,
            expected_blob_sha=blob_sha,
        )
        self.cache.put_source(source)
        return source

    def last_pinned_file_change(
        self,
        repository: str,
        commit_sha: str,
        path: str,
    ) -> str | None:
        """Return the last commit date touching a file at or before its pinned commit."""
        _sha(commit_sha, "pinned file history")
        PinnedSource(
            repository=repository, commit_sha=commit_sha, path=path, content=b""
        )
        response = self._get(
            _url(
                repository,
                f"commits?sha={commit_sha}&path={quote(path, safe='')}&per_page=1",
            )
        )
        response.raise_for_status()
        commits = response.json()
        if not isinstance(commits, list) or len(commits) > 1:
            raise SnapshotSourceError(
                "Invalid pinned file history response",
                code="snapshot.source.history_response_invalid",
            )
        if not commits:
            return None
        entry = commits[0]
        if not isinstance(entry, Mapping) or not isinstance(
            entry.get("commit"), Mapping
        ):
            raise SnapshotSourceError(
                "Invalid pinned file history entry",
                code="snapshot.source.history_entry_invalid",
            )
        _response_sha(entry.get("sha"), "pinned file history entry")
        details = entry["commit"]
        committer = details.get("committer") if isinstance(details, Mapping) else None
        date = committer.get("date") if isinstance(committer, Mapping) else None
        if not isinstance(date, str):
            raise SnapshotSourceError(
                "Pinned file history lacks a commit date",
                code="snapshot.source.history_date_missing",
            )
        try:
            parsed = datetime.fromisoformat(date.replace("Z", "+00:00"))
        except ValueError as error:
            raise SnapshotSourceError(
                "Invalid pinned file history date",
                code="snapshot.source.history_date_invalid",
            ) from error
        if parsed.tzinfo is None:
            raise SnapshotSourceError(
                "Pinned file history date lacks a timezone",
                code="snapshot.source.history_timezone_missing",
            )
        return (
            parsed.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
        )

    def list_pinned_directory(
        self,
        repository: str,
        commit_sha: str,
        directory: str,
    ) -> tuple[PinnedDirectoryFile, ...]:
        """List one GitHub directory at a verified commit; file bytes remain separate reads."""
        _sha(commit_sha, "pinned directory")
        PinnedSource(
            repository=repository,
            commit_sha=commit_sha,
            path=f"{directory}/_",
            content=b"",
        )
        response = self._get(
            _url(repository, f"contents/{quote(directory, safe='/')}?ref={commit_sha}")
        )
        if response.status_code == 404:
            return ()
        response.raise_for_status()
        entries = response.json()
        if not isinstance(entries, list):
            raise SnapshotSourceError(
                "GitHub directory listing is invalid",
                code="snapshot.source.directory_response_invalid",
            )
        if len(entries) >= 1000:
            raise SnapshotSourceError(
                "GitHub directory listing reaches its 1000-entry limit",
                code="snapshot.source.directory_limit_exceeded",
            )
        files: list[PinnedDirectoryFile] = []
        for entry in entries:
            if not isinstance(entry, Mapping):
                raise SnapshotSourceError(
                    "Invalid GitHub directory entry",
                    code="snapshot.source.directory_entry_invalid",
                )
            if entry.get("type") != "file":
                continue
            name, path = entry.get("name"), entry.get("path")
            if (
                not isinstance(name, str)
                or not isinstance(path, str)
                or path != f"{directory}/{name}"
            ):
                raise SnapshotSourceError(
                    "GitHub directory entry has an unexpected path",
                    code="snapshot.source.directory_path_mismatch",
                )
            try:
                PinnedSource(
                    repository=repository, commit_sha=commit_sha, path=path, content=b""
                )
            except ValueError as error:
                raise SnapshotSourceError(
                    "The source returned an invalid directory path.",
                    code="snapshot.source.directory_path_invalid",
                ) from error
            files.append(
                PinnedDirectoryFile(
                    name=name,
                    path=path,
                    blob_sha=_response_sha(entry.get("sha"), path),
                )
            )
        return tuple(files)

    def resolve_file(
        self,
        repository: str,
        ref_type: RefType,
        ref_name: str,
        path: str,
        *,
        allow_stale: bool = False,
    ) -> ResolvedFile:
        ref = self.resolve_ref(repository, ref_type, ref_name, allow_stale=allow_stale)
        try:
            source = self.read_pinned_file(repository, ref.commit_sha, path)
        except (requests.RequestException, OSError, TimeoutError) as error:
            if ref.freshness == "stale":
                raise StaleSnapshotError(
                    f"Pinned bytes unavailable for stale {repository}:{ref_name}",
                    code="snapshot.source.stale_bytes_unavailable",
                ) from error
            raise
        return ResolvedFile(source=source, ref=ref)

    def require_fresh_for_publish(self, resolved: ResolvedRef | ResolvedFile) -> None:
        original = resolved.ref if isinstance(resolved, ResolvedFile) else resolved
        if original.freshness != "verified":
            raise StaleSnapshotError(
                "Publishing requires a verified current head",
                code="snapshot.source.freshness_unverified",
            )
        current = self.resolve_ref(
            original.repository, original.ref_type, original.ref_name
        )
        if current.ref_moved and current.ref_type == "tag":
            raise MovedTagError(
                f"Release tag moved: {current.repository}:{current.ref_name}",
                code="snapshot.source.tag_moved",
            )
        if current.commit_sha != original.commit_sha:
            raise StaleSnapshotError(
                "Git ref moved since snapshot resolution",
                code="snapshot.source.ref_changed",
            )

    def invalidate(
        self,
        repository: str,
        *,
        ref_type: RefType | None = None,
        ref_name: str | None = None,
    ) -> None:
        self.cache.invalidate(repository, ref_type=ref_type, ref_name=ref_name)
