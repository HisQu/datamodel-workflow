"""GitHub ref and pinned-content verification without network access."""

from __future__ import annotations
from collections.abc import Mapping
import pytest
import requests
from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError
from datamodel_workflow.datamodel.snapshots.models import git_blob_sha
from datamodel_workflow.datamodel.snapshots.errors import (
    MovedTagError,
    SnapshotSourceError,
    StaleSnapshotError,
)
from datamodel_workflow.runtime.snapshot_source import SnapshotSource
from tests.support.snapshots import cache

from tests.support.snapshot_http import REPO, A, B, BODY, Response, ref, file, FakeGet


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


@pytest.mark.parametrize(
    "response,code",
    [
        (Response(200, {}), "snapshot.source.object_missing"),
        (Response(200, {"object": {"sha": A}}), "snapshot.source.object_type_missing"),
        (
            Response(200, {"object": {"sha": "invalid", "type": "commit"}}),
            "snapshot.source.sha_invalid",
        ),
        (
            Response(200, {"object": {"sha": A, "type": "tree"}}),
            "snapshot.source.commit_required",
        ),
        (Response(304), "snapshot.source.conditional_response_invalid"),
    ],
)
def test_upstream_ref_failures_have_codes_and_do_not_populate_the_cache(response, code):
    get = FakeGet()
    get.answers = [response, ref(A)]
    source = SnapshotSource(cache(), get)
    with pytest.raises(SnapshotSourceError) as failure:
        source.resolve_ref(REPO, "branch", "main")
    assert failure.value.code == code
    assert source.cache.get_ref(REPO, "branch", "main").get("commit_sha") is None
    assert source.resolve_ref(REPO, "branch", "main").commit_sha == A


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
    with pytest.raises(MovedTagError) as failure:
        source.require_fresh_for_publish(new)
    assert failure.value.code == "snapshot.source.tag_moved"


def test_stale_read_is_explicit_and_publish_rechecks_head():
    get = FakeGet()
    get.answers = [ref(A), file(), requests.ConnectionError("offline"), ref(B)]
    source = SnapshotSource(cache(), get)
    old = source.resolve_file(REPO, "branch", "main", "core/a.ttl")
    stale = source.resolve_file(REPO, "branch", "main", "core/a.ttl", allow_stale=True)
    assert stale.freshness == "stale" and stale.source == old.source
    with pytest.raises(StaleSnapshotError) as failure:
        source.require_fresh_for_publish(stale)
    assert failure.value.code == "snapshot.source.freshness_unverified"
    assert len(get.calls) == 3  # An already stale result fails before a head recheck.
    with pytest.raises(StaleSnapshotError) as failure:
        source.require_fresh_for_publish(old)
    assert failure.value.code == "snapshot.source.ref_changed"
    assert len(get.calls) == 4
    assert source.cache.get_ref(REPO, "branch", "main")["commit_sha"] == B
    assert source.read_pinned_file(REPO, A, "core/a.ttl") == old.source


def test_annotated_tag_peels_to_commit_and_rejects_tree():
    get = FakeGet()
    get.answers = [
        Response(200, {"object": {"sha": A, "type": "tag"}}),
        Response(200, {"object": {"sha": B, "type": "commit"}}),
    ]
    source = SnapshotSource(cache(), get)
    assert source.resolve_ref(REPO, "tag", "v1").commit_sha == B
    assert get.calls[1][0].endswith(f"git/tags/{A}")


def test_bad_blob_and_bad_path_fail_before_cache_population():
    get = FakeGet()
    get.answers = [ref(A), file(sha="0" * 40)]
    source = SnapshotSource(cache(), get)
    with pytest.raises(SnapshotIntegrityError):
        source.resolve_file(REPO, "branch", "main", "core/a.ttl")
    assert source.cache.blobs.data == {}
    count = len(get.calls)
    with pytest.raises(ValueError):
        source.read_pinned_file(REPO, A, "../escape.ttl")
    assert len(get.calls) == count
    get.answers = [file()]
    assert source.read_pinned_file(REPO, A, "core/a.ttl").content == BODY


def test_pinned_directory_listing_uses_validated_snapshot_source_boundary():
    directory = "prompts/personal/alice"
    path = f"{directory}/recipe.yaml"
    get = FakeGet()
    get.answers = [
        Response(
            200,
            [
                {"type": "file", "name": "recipe.yaml", "path": path, "sha": B},
                {"type": "dir", "name": "nested", "path": f"{directory}/nested"},
            ],
        ),
        Response(404),
    ]
    source = SnapshotSource(cache(), get)
    listed = source.list_pinned_directory(REPO, A, directory)
    assert [(item.name, item.path, item.blob_sha) for item in listed] == [
        ("recipe.yaml", path, B),
    ]
    assert get.calls[0][0].endswith(f"contents/{directory}?ref={A}")
    assert source.list_pinned_directory(REPO, A, "prompts/personal/other") == ()
    with pytest.raises(ValueError):
        source.list_pinned_directory(REPO, A, "../escape")
    assert len(get.calls) == 2


def test_pinned_file_history_reports_last_touch_date_or_unknown() -> None:
    get = FakeGet()
    get.answers = [
        Response(
            200, [{"sha": B, "commit": {"committer": {"date": "2026-06-29T09:01:24Z"}}}]
        ),
        Response(200, []),
        Response(200, [{"sha": B, "commit": {"committer": {"date": "bad"}}}]),
    ]
    source = SnapshotSource(cache(), get)
    assert (
        source.last_pinned_file_change(REPO, A, "prompts/annotation.yaml")
        == "2026-06-29T09:01:24Z"
    )
    assert get.calls[0][0].endswith(
        f"commits?sha={A}&path=prompts%2Fannotation.yaml&per_page=1"
    )
    assert source.last_pinned_file_change(REPO, A, "prompts/annotation.yaml") is None
    with pytest.raises(SnapshotSourceError) as failure:
        source.last_pinned_file_change(REPO, A, "prompts/annotation.yaml")
    assert failure.value.code == "snapshot.source.history_date_invalid"
    assert source.cache.blobs.data == {} and source.cache.manifests.data == {}
    with pytest.raises(ValueError):
        source.last_pinned_file_change(REPO, A, "../escape.yaml")
    assert len(get.calls) == 3


def test_pinned_directory_rejects_untrusted_listing_and_github_limit():
    directory = "prompts/personal/alice"
    get = FakeGet()
    get.answers = [
        Response(
            200,
            [
                {
                    "type": "file",
                    "name": "recipe.yaml",
                    "path": "prompts/personal/bob/recipe.yaml",
                    "sha": B,
                }
            ],
        ),
        Response(200, [{"type": "dir"}] * 1000),
    ]
    source = SnapshotSource(cache(), get)
    with pytest.raises(SnapshotSourceError) as failure:
        source.list_pinned_directory(REPO, A, directory)
    assert failure.value.code == "snapshot.source.directory_path_mismatch"
    assert len(get.calls) == 1 and len(get.answers) == 1
    with pytest.raises(SnapshotSourceError) as failure:
        source.list_pinned_directory(REPO, A, directory)
    assert failure.value.code == "snapshot.source.directory_limit_exceeded"
    assert len(get.calls) == 2 and get.answers == []
    assert all(call[0].endswith(f"contents/{directory}?ref={A}") for call in get.calls)
    assert source.cache.blobs.data == {} and source.cache.manifests.data == {}
    get.answers = [
        Response(
            200,
            [
                {
                    "type": "file",
                    "name": "recipe.yaml",
                    "path": f"{directory}/recipe.yaml",
                    "sha": B,
                }
            ],
        )
    ]
    assert (
        source.list_pinned_directory(REPO, A, directory)[0].path
        == f"{directory}/recipe.yaml"
    )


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
    source.cache.put_ref(REPO, "branch", "main", commit_sha=A, etag=None, generation=0)
    stale = source.resolve_file(REPO, "branch", "main", "core/a.ttl", allow_stale=True)
    assert stale.freshness == "stale" and stale.source == original.source
