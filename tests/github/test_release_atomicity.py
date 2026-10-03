from datamodel_workflow.runtime import ontology_source
import base64
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import requests
from fastapi import HTTPException

from datamodel_workflow.runtime import github as github_io
from datamodel_workflow.datamodel.sources.references import OntologyVersionIdentity
from datamodel_workflow.routes import ontology_publication as ontology


@pytest.fixture
def remote(monkeypatch):
    state = SimpleNamespace(
        head="base",
        calls=[],
        blobs={},
        tree={},
        commits=[],
        tags={},
        fail_blob=None,
        concurrent=False,
        race_on_patch=False,
        advance_after_patch=False,
    )

    def request(method, url, **kwargs):
        path = url.split("/git/")[1]
        payload = kwargs.get("json", {})
        state.calls.append((method, path, payload))
        status, result = 200, {}
        if path == "commits/base":
            result = {"tree": {"sha": "base-tree"}}
        elif path == "ref/heads/main":
            result = {
                "object": {"sha": "concurrent" if state.concurrent else state.head}
            }
        elif path.startswith("ref/tags/"):
            tag = path.removeprefix("ref/tags/")
            status = 200 if tag in state.tags else 404
            result = {"object": {"sha": state.tags.get(tag)}}
        elif path == "blobs":
            sha = f"blob-{len(state.blobs)}"
            status = 500 if len(state.blobs) == state.fail_blob else 201
            if status == 201:
                state.blobs[sha] = base64.b64decode(payload["content"]).decode("utf-8")
            result = {"sha": sha}
        elif path == "trees":
            assert payload["base_tree"] == "base-tree"
            state.tree = {
                entry["path"]: state.blobs[entry["sha"]] for entry in payload["tree"]
            }
            result = {"sha": "release-tree"}
        elif path == "commits":
            state.commits.append(payload)
            result = {"sha": "release"}
        elif path in {"refs/heads/main", "refs/heads/proposal"}:
            assert payload == {"sha": "release", "force": False}
            if state.race_on_patch:
                state.head = "concurrent"
                status = 422  # Sibling commits cannot fast-forward each other.
            else:
                state.head = "later" if state.advance_after_patch else "release"
        elif path == "refs":
            tag = payload["ref"].removeprefix("refs/tags/")
            if tag in state.tags:
                status = 422
            else:
                state.tags[tag] = payload["sha"]
        else:
            pytest.fail(f"Unexpected GitHub request: {method} {path}")
        response = requests.Response()
        response.status_code = status
        response._content = json.dumps(result).encode()
        return response

    monkeypatch.setattr(
        github_io, "get_github_write_headers", lambda: {"Authorization": "test"}
    )
    monkeypatch.setattr(github_io.requests, "request", request)
    monkeypatch.setattr(github_io, "invalidate_snapshot_refs", lambda *a, **kw: None)
    monkeypatch.setattr(
        ontology_source,
        "get_head_commit_sha",
        lambda *a: "concurrent" if state.concurrent else state.head,
    )
    monkeypatch.setattr(
        ontology, "get_head_commit_sha", ontology_source.get_head_commit_sha
    )
    return state


def test_mid_blob_failure_does_not_advance_branch(remote):
    remote.fail_blob = 1
    with pytest.raises(requests.HTTPError):
        github_io.commit_files(
            "repo",
            {"a.ttl": b"a", "b.ttl": b"b"},
            message="release",
            base_tree="base-tree",
            parent_commit="base",
        )
    assert remote.head == "base"
    assert not remote.commits
    assert not any(method == "PATCH" for method, _, _ in remote.calls)


@pytest.mark.parametrize("race_on_patch", [False, True])
def test_concurrent_branch_change_is_rejected(remote, race_on_patch):
    remote.race_on_patch = race_on_patch
    remote.concurrent = not race_on_patch
    with pytest.raises(github_io.GitHubPublicationConflictError):
        ontology_source.publish_release_files({"a.ttl": "a"}, "release", "main", "base")
    assert remote.head != "release"
    assert not remote.tags


@pytest.fixture
def release(monkeypatch, remote):
    ttl = "@prefix owl: <http://www.w3.org/2002/07/owl#> . <https://hisqu.de/rgo#Person> a owl:Class ."
    raw = {
        entry.id: ttl + f"\n# raw {entry.id}"
        for entry in ontology.ontology_file_manifest()
    }
    processed = {key: value + "\n# processed" for key, value in raw.items()}
    reads = []

    def load_file(repo, path, *, ref_type, ref_name):
        assert ref_type == "commit"
        reads.append((path, ref_name))
        return (
            "Person\n"
            if path == ontology.ANNOTATION_RELEVANT_LABELS_PATH
            else "previous changelog",
            ref_name,
            "blob",
        )

    monkeypatch.setattr(ontology_source, "read_github_file_at_ref", load_file)
    monkeypatch.setattr(ontology, "process_ontology_file_set", lambda _: processed)
    monkeypatch.setattr(
        ontology, "generate_annotation_guidelines", lambda *a: "guidelines"
    )
    monkeypatch.setattr(ontology, "_tr", lambda *a, **kw: "success")
    monkeypatch.setattr(
        ontology.branch_storage, "update_branch_latest_version", AsyncMock()
    )
    return SimpleNamespace(raw=raw, processed=processed, reads=reads)


async def publish(release):
    return await ontology.publish_ontology_file_release(
        publication=ontology.OntologyReleasePublication(
            version_identity=OntologyVersionIdentity(branch="main", version="2.0.0"),
            prepared_release=ontology.prepare_ontology_file_release(
                release.raw, None, "base"
            ),
            changelog_entry="changes",
            branch_context=ontology.branch_storage.build_branch_context("main"),
        ),
        http_request=None,
        current_user={"_id": "user"},
    )


@pytest.mark.asyncio
async def test_release_commits_all_files_and_tags_exact_commit(remote, release):
    remote.advance_after_patch = True
    response, _ = await publish(release)
    assert len(remote.tree) == 16
    for entry in ontology.ontology_file_manifest():
        assert remote.tree[entry.raw_path] == release.raw[entry.id]
        assert remote.tree[entry.processed_path] == release.processed[entry.id]
    assert (
        remote.tree[ontology.ANNOTATION_RELEVANT_LABELS_PATH]
        == "https://hisqu.de/rgo#Person\n"
    )
    assert remote.tree[ontology.ANNOTATION_GUIDELINES_PATH] == "guidelines"
    assert remote.tree[ontology.VERSION_FILE] == "2.0.0\n"
    assert remote.tree[ontology.CHANGELOG_FILE].endswith("previous changelog")
    assert len(remote.commits) == 1
    assert remote.commits[0]["parents"] == ["base"]
    assert release.reads == [
        (ontology.ANNOTATION_RELEVANT_LABELS_PATH, "base"),
        (ontology.CHANGELOG_FILE, "base"),
    ]
    assert remote.head == "later"
    assert remote.tags == {"main_v2.0.0": "release"}
    assert response["commit"] == "release"


@pytest.mark.asyncio
async def test_initial_branch_release_uses_branch_changelog_without_updating_registry(
    remote, release
):
    publication = ontology.OntologyReleasePublication(
        version_identity=OntologyVersionIdentity(branch="proposal", version="0.1.0"),
        prepared_release=ontology.prepare_ontology_file_release(
            release.raw, None, "base"
        ),
        branch_context=ontology.branch_storage.build_branch_context("proposal"),
        changelog_entry="Initial branch",
        commit_prefix="[BRANCH]",
        expected_head="base",
        purpose="branch_creation",
    )
    response, context = await ontology.publish_ontology_file_release(
        publication=publication,
        http_request=None,
        current_user={"_id": "user"},
    )
    assert context.branch_slug == "proposal"
    assert release.reads == [(ontology.ANNOTATION_RELEVANT_LABELS_PATH, "base")]
    assert (
        "_Branch created by User user (user@hisqu.de)_"
        in remote.tree[ontology.CHANGELOG_FILE]
    )
    assert "previous changelog" not in remote.tree[ontology.CHANGELOG_FILE]
    assert remote.commits[0]["message"] == "[BRANCH] release ontology 0.1.0"
    assert remote.tags == {"proposal_v0.1.0": "release"}
    assert response["tag"] == "proposal_v0.1.0"
    ontology.branch_storage.update_branch_latest_version.assert_not_awaited()


@pytest.mark.asyncio
async def test_existing_release_tag_rejects_without_branch_mutation(remote, release):
    remote.tags["main_v2.0.0"] = "old-release"
    with pytest.raises(HTTPException) as exc:
        await publish(release)
    assert exc.value.status_code == 409
    assert remote.head == "base"
    assert not remote.blobs


@pytest.mark.asyncio
async def test_release_blob_failure_preserves_branch_and_metadata(remote, release):
    remote.fail_blob = 6
    with pytest.raises(requests.HTTPError):
        await publish(release)
    assert remote.head == "base"
    assert not remote.commits
    assert not remote.tags
    ontology.branch_storage.update_branch_latest_version.assert_not_awaited()


@pytest.mark.asyncio
async def test_legacy_merge_carries_forward_modules_from_pinned_base(
    monkeypatch, remote, release
):
    context = ontology.branch_storage.build_branch_context("main")
    reads = []
    entries = ontology.ontology_file_manifest()
    by_path = {entry.raw_path: release.raw[entry.id] for entry in entries}

    def load_file(repo, path, *, ref_type, ref_name):
        assert ref_type == "commit"
        reads.append((path, ref_name))
        return by_path[path], ref_name, "blob"

    write = AsyncMock(return_value=({}, context))
    monkeypatch.setattr(ontology_source, "read_github_file_at_ref", load_file)
    monkeypatch.setattr(ontology, "read_github_file_at_ref", load_file)
    monkeypatch.setattr(ontology, "publish_ontology_file_release", write)
    payload = SimpleNamespace(
        ontology_identity=OntologyVersionIdentity(branch="main", version="2.0.0"),
        ontology_files=[],
        ttl_content=release.raw[entries[0].id],
        changelog_entry="changes",
        commit_prefix=None,
        annotation_labels=["Person"],
    )
    await ontology._upload_ontology_files_to_github(
        payload=payload,
        http_request=None,
        current_user={"_id": "user"},
        branch_context=context,
    )
    assert reads == [
        (entry.raw_path, "base") for entry in entries if not entry.generation_context
    ]
    publication = write.await_args.kwargs["publication"]
    assert publication.expected_head == "base"
    prepared = publication.prepared_release
    assert {
        entry.id: prepared.files[entry.raw_path] for entry in entries
    } == release.raw


@pytest.mark.parametrize("existing_sha", ["release", "other"])
def test_tag_retry_only_accepts_the_exact_commit(remote, existing_sha):
    remote.tags["main_v2.0.0"] = existing_sha
    if existing_sha == "release":
        github_io.create_tag_ref("repo", "main_v2.0.0", "release")
    else:
        with pytest.raises(github_io.GitHubPublicationConflictError):
            github_io.create_tag_ref("repo", "main_v2.0.0", "release")
    assert remote.tags["main_v2.0.0"] == existing_sha


@pytest.mark.asyncio
async def test_late_tag_conflict_keeps_both_snapshots_and_reports_conflict(
    monkeypatch, remote, release
):
    create_tag = ontology.create_tag_ref

    def competing_tag(repo, name, commit):
        remote.tags[name] = "competing-release"
        create_tag(repo, name, commit)

    monkeypatch.setattr(ontology, "create_tag_ref", competing_tag)
    with pytest.raises(HTTPException) as exc:
        await publish(release)
    assert exc.value.status_code == 409
    assert remote.head == "release"
    assert len(remote.tree) == 16
    assert remote.tags == {"main_v2.0.0": "competing-release"}
    ontology.branch_storage.update_branch_latest_version.assert_not_awaited()
