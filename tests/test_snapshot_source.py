"""GitHub ref and pinned-content verification without network access."""

from __future__ import annotations

import base64
from collections.abc import Mapping
from typing import Any

import pytest
import requests

from src.datamodel_workflow.datamodel_snapshots.content_cache import (
    SnapshotIntegrityError,
)
from src.datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from src.datamodel_workflow.datamodel_snapshots.source import (
    MovedTagError,
    SnapshotSource,
    StaleSnapshotError,
)
from tests.test_content_cache import cache

REPO = "HisQu/Repo"
A = "a" * 40
B = "b" * 40
BODY = b"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"


class Response:
    def __init__(self, status: int, payload: dict[str, Any] | None = None,
                 etag: str | None = None) -> None:
        self.status_code = status
        self.payload = payload or {}
        self.headers = {"ETag": etag} if etag else {}

    def json(self) -> dict[str, Any]:
        return self.payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def ref(sha: str, etag: str = '"v1"') -> Response:
    return Response(200, {"object": {"sha": sha, "type": "commit"}}, etag)


def file(content: bytes = BODY, *, sha: str | None = None) -> Response:
    return Response(200, {
        "type": "file", "encoding": "base64",
        "content": base64.b64encode(content).decode() + "\n",
        "sha": sha or git_blob_sha(content),
    })


class FakeGet:
    def __init__(self) -> None:
        self.answers: list[Response | Exception] = []
        self.calls: list[tuple[str, dict[str, str]]] = []

    def __call__(self, url: str, headers: Mapping[str, str]) -> Response:
        self.calls.append((url, dict(headers)))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def test_ref_then_pinned_file_304_and_immutable_blob_reuse():
    get = FakeGet()
    get.answers = [ref(A), file(), Response(304)]
    source = SnapshotSource(cache(), get)
    first = source.resolve_file(REPO, "branch", "feature/a", "core/a.ttl")
    second = source.resolve_file(REPO, "branch", "feature/a", "core/a.ttl")
    assert first.source == second.source
    assert first.source.expected_blob_sha == git_blob_sha(BODY)
    assert first.ref.commit_sha == A and second.freshness == "verified"
    assert get.calls[1][0].endswith(f"contents/core/a.ttl?ref={A}")
    assert get.calls[2][1]["If-None-Match"] == '"v1"'
    assert len(get.calls) == 3


def test_invalidation_race_does_not_repopulate_old_ref():
    store = cache()
    get = FakeGet()
    source = SnapshotSource(store, get)
    def racing(url: str, headers: Mapping[str, str]) -> Response:
        if len(get.calls) == 0:
            store.invalidate(REPO)
        get.calls.append((url, dict(headers)))
        return ref(A) if len(get.calls) == 1 else ref(B)
    source.request = racing
    resolved = source.resolve_ref(REPO, "branch", "main")
    assert resolved.commit_sha == B
    assert store.get_ref(REPO, "branch", "main")["commit_sha"] == B


def test_tag_move_is_flagged_and_historical_blob_survives():
    get = FakeGet()
    get.answers = [ref(A), file(), ref(B), file(), Response(304)]
    source = SnapshotSource(cache(), get)
    old = source.resolve_file(REPO, "tag", "v1", "core/a.ttl")
    source.invalidate(REPO, ref_type="tag", ref_name="v1")
    new = source.resolve_file(REPO, "tag", "v1", "core/a.ttl")
    assert old.source.commit_sha == A and new.source.commit_sha == B
    assert new.ref_moved
    assert source.read_pinned_file(REPO, A, "core/a.ttl") == old.source
    with pytest.raises(MovedTagError):
        source.require_fresh_for_publish(new)


def test_stale_read_is_explicit_and_publish_rechecks_head():
    get = FakeGet()
    get.answers = [ref(A), file(), requests.ConnectionError("offline"), ref(B)]
    source = SnapshotSource(cache(), get)
    old = source.resolve_file(REPO, "branch", "main", "core/a.ttl")
    stale = source.resolve_file(REPO, "branch", "main", "core/a.ttl", allow_stale=True)
    assert stale.freshness == "stale" and stale.source == old.source
    with pytest.raises(StaleSnapshotError):
        source.require_fresh_for_publish(stale)
    with pytest.raises(StaleSnapshotError, match="moved"):
        source.require_fresh_for_publish(old)


def test_annotated_tag_peels_to_commit_and_rejects_tree():
    get = FakeGet()
    get.answers = [Response(200, {"object": {"sha": A, "type": "tag"}}),
                   Response(200, {"object": {"sha": B, "type": "commit"}})]
    source = SnapshotSource(cache(), get)
    assert source.resolve_ref(REPO, "tag", "v1").commit_sha == B
    assert get.calls[1][0].endswith(f"git/tags/{A}")


def test_bad_blob_and_bad_path_fail_before_cache_population():
    get = FakeGet()
    get.answers = [ref(A), file(sha="0" * 40)]
    source = SnapshotSource(cache(), get)
    with pytest.raises(SnapshotIntegrityError, match="blob"):
        source.resolve_file(REPO, "branch", "main", "core/a.ttl")
    count = len(get.calls)
    with pytest.raises(ValueError):
        source.read_pinned_file(REPO, A, "../escape.ttl")
    assert len(get.calls) == count


def test_404_does_not_fall_back_to_stale():
    get = FakeGet()
    get.answers = [ref(A), Response(404)]
    source = SnapshotSource(cache(), get)
    source.resolve_ref(REPO, "branch", "main")
    with pytest.raises(requests.HTTPError):
        source.resolve_ref(REPO, "branch", "main", allow_stale=True)


def test_verified_immutable_commit_and_5xx_stale_behavior():
    get = FakeGet()
    get.answers = [Response(200, {"sha": A}), file(), Response(503)]
    source = SnapshotSource(cache(), get)
    original = source.resolve_file(REPO, "commit", A, "core/a.ttl")
    assert source.resolve_file(REPO, "commit", A, "core/a.ttl") == original
    assert len(get.calls) == 2
    source.cache.put_ref(REPO, "branch", "main", commit_sha=A,
                         etag=None, generation=0)
    stale = source.resolve_file(REPO, "branch", "main", "core/a.ttl", allow_stale=True)
    assert stale.freshness == "stale" and stale.source == original.source
