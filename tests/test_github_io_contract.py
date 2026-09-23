import pytest
from types import SimpleNamespace

import src.datamodel_workflow.github_io as github_io


@pytest.fixture(autouse=True)
def _fake_github_auth(monkeypatch):
    class _Auth:
        def headers(self):
            return {
                "Authorization": "Bearer installation-token",
                "Accept": "application/vnd.github+json",
            }

    monkeypatch.setattr(github_io, "_github_auth", _Auth())
    monkeypatch.setattr(
        github_io, "get_snapshot_source",
        lambda: SimpleNamespace(invalidate=lambda *args, **kwargs: None),
    )


def test_build_scoped_tag_name_formats_branch_version():
    assert github_io.build_scoped_tag_name("main", "1.5.8") == "main_v1.5.8"
    assert github_io.build_scoped_tag_name("draft-a", "v1.5.8") == "draft-a_v1.5.8"
    assert (
        github_io.build_scoped_tag_name("draft-a", "draft-a_v1.5.8") == "draft-a_v1.5.8"
    )


def test_get_processed_ontology_content_uses_branch_scoped_tag(monkeypatch):
    captured = {}

    def _fake_get_file_from_tag(repo_name: str, file_path: str, tag: str):
        captured["repo_name"] = repo_name
        captured["file_path"] = file_path
        captured["tag"] = tag
        return "ttl-content", "sha-1"

    monkeypatch.setattr(github_io, "_get_file_from_tag", _fake_get_file_from_tag)

    content = github_io.get_processed_ontology_content("1.5.8", branch_slug="main")

    assert content == "ttl-content"
    assert captured["repo_name"] == github_io.ONTOLOGY_REPO_NAME
    assert captured["file_path"] == github_io.ONTOLOGY_TTL_PROCESSED
    assert captured["tag"] == "main_v1.5.8"


def test_processed_ontology_helper_accepts_existing_scoped_tag(monkeypatch):
    captured = {}

    def _fake_get_file_from_tag(repo_name: str, file_path: str, tag: str):
        captured["tag"] = tag
        return "ttl-content", "sha-2"

    monkeypatch.setattr(github_io, "_get_file_from_tag", _fake_get_file_from_tag)

    content = github_io._get_processed_ontology_content(
        "analysis_v1.5.8", branch_slug="analysis"
    )

    assert content == "ttl-content"
    assert captured["tag"] == "analysis_v1.5.8"


def test_get_github_tags_filters_by_branch(monkeypatch):
    class _Response:
        def raise_for_status(self):
            return None

        def json(self):
            return [
                {"name": "main_v1.0.0", "commit": {"sha": "sha-main"}},
                {"name": "draft_v0.1.0", "commit": {"sha": "sha-draft"}},
            ]

    monkeypatch.setattr(github_io.session, "get", lambda *_args, **_kwargs: _Response())

    tags = github_io._get_github_tags(github_io.ONTOLOGY_REPO_NAME, "draft")

    assert tags == [
        {
            "name": "v0.1.0",
            "scoped_name": "draft_v0.1.0",
            "commit": "sha-draft",
        }
    ]


def test_get_github_tags_paginates_before_filtering(monkeypatch):
    class _Response:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    calls = []

    def _fake_get(_url, **kwargs):
        calls.append(kwargs.get("params"))
        page = kwargs.get("params", {}).get("page")
        if page == 1:
            return _Response(
                [
                    {"name": f"main_v1.0.{idx}", "commit": {"sha": f"sha-{idx}"}}
                    for idx in range(100)
                ]
            )
        return _Response([{"name": "draft_v0.2.0", "commit": {"sha": "sha-draft-2"}}])

    monkeypatch.setattr(github_io.session, "get", _fake_get)

    tags = github_io._get_github_tags(github_io.ONTOLOGY_REPO_NAME, "draft")

    assert calls == [{"per_page": 100, "page": 1}, {"per_page": 100, "page": 2}]
    assert tags == [
        {
            "name": "v0.2.0",
            "scoped_name": "draft_v0.2.0",
            "commit": "sha-draft-2",
        }
    ]


def test_get_file_from_ref_returns_content_commit_and_blob(monkeypatch):
    captured = {}

    def resolve(repository, kind, name, path):
        captured.update(repository=repository, kind=kind, name=name, path=path)
        return SimpleNamespace(ref_moved=False, source=SimpleNamespace(
            content=b"ttl", commit_sha="a" * 40, expected_blob_sha="b" * 40,
        ))

    monkeypatch.setattr(github_io, "get_snapshot_source", lambda: SimpleNamespace(resolve_file=resolve))

    content, commit_sha, blob_sha = github_io._get_file_from_ref(
        github_io.ONTOLOGY_REPO_NAME,
        github_io.ONTOLOGY_TTL_PROCESSED,
        ref_type="branch",
        ref_name="feature/foo",
    )

    assert content == "ttl"
    assert commit_sha == "a" * 40
    assert blob_sha == "b" * 40
    assert captured == {
        "repository": "HisQu/" + github_io.ONTOLOGY_REPO_NAME,
        "kind": "branch", "name": "feature/foo", "path": github_io.ONTOLOGY_TTL_PROCESSED,
    }


def test_moved_release_tag_keeps_typed_error(monkeypatch):
    def resolve(repository, kind, name, path):
        return SimpleNamespace(ref_moved=True)

    monkeypatch.setattr(github_io, "get_snapshot_source", lambda: SimpleNamespace(resolve_file=resolve))
    with pytest.raises(github_io.MovedReleaseTagError, match="recorded commit"):
        github_io._get_file_from_ref(
            github_io.ONTOLOGY_REPO_NAME, github_io.ONTOLOGY_TTL_RAW,
            ref_type="tag", ref_name="main_v1.0.0",
        )


def test_build_scoped_tag_name_rejects_version_from_another_branch():
    with pytest.raises(ValueError, match="belongs to branch"):
        github_io.build_scoped_tag_name("main", "test_lotta_v0.1.0")


def test_put_github_file_requires_explicit_branch():
    with pytest.raises(TypeError):
        github_io._put_github_file("repo", "file", "content", "message")


def test_commit_source_keeps_requested_revision_without_redundant_history_lookup(monkeypatch):
    def resolve(repository, kind, name, path):
        assert kind == "commit"
        assert name == "c" * 40
        return SimpleNamespace(ref_moved=False, source=SimpleNamespace(
            content=b"ttl", commit_sha=name, expected_blob_sha="b" * 40,
        ))

    monkeypatch.setattr(github_io, "get_snapshot_source", lambda: SimpleNamespace(resolve_file=resolve))

    content, commit_sha, blob_sha = github_io._get_file_from_ref(
        github_io.ONTOLOGY_REPO_NAME,
        github_io.ONTOLOGY_TTL_PROCESSED,
        ref_type="commit",
        ref_name="c" * 40,
    )

    assert content == "ttl"
    assert commit_sha == "c" * 40
    assert blob_sha == "b" * 40


def test_create_branch_ref_posts_head_ref(monkeypatch):
    captured = {}

    def _fake_get_head(_repo_name, source_branch="main"):
        captured["source_branch"] = source_branch
        return "sha-source"

    class _Response:
        def raise_for_status(self):
            return None

    def _fake_post(url, headers, json):
        captured["url"] = url
        captured["json"] = json
        return _Response()

    monkeypatch.setattr(github_io, "get_head_commit_sha", _fake_get_head)
    monkeypatch.setattr(github_io.requests, "post", _fake_post)
    monkeypatch.setattr(
        github_io, "_invalidate_cache_urls", lambda *_args, **_kwargs: None
    )

    commit_sha = github_io.create_branch_ref(
        github_io.ONTOLOGY_REPO_NAME, "analysis", "main"
    )

    assert commit_sha == "sha-source"
    assert captured["source_branch"] == "main"
    assert captured["json"] == {"ref": "refs/heads/analysis", "sha": "sha-source"}


def test_invalidate_cache_urls_deletes_cached_responses_by_url(monkeypatch):
    deleted_keys = []

    class _CachedResponse:
        def __init__(self, url: str):
            self.url = url

    class _Responses:
        def items(self):
            return [
                (
                    "tag-page-key",
                    _CachedResponse(
                        "https://api.github.com/repos/HisQu/Ontology-Development/tags?page=1&per_page=100"
                    ),
                ),
                (
                    "file-key",
                    _CachedResponse(
                        "https://api.github.com/repos/HisQu/Ontology-Development/contents/files/guidelines/rg_annotation_guidelines.md?ref=analysis"
                    ),
                ),
                (
                    "unrelated-key",
                    _CachedResponse("https://api.github.com/repos/HisQu/Other/tags"),
                ),
            ]

    class _Cache:
        responses = _Responses()

        def delete(self, *keys):
            deleted_keys.extend(keys)

    monkeypatch.setattr(github_io.session, "cache", _Cache())

    github_io._invalidate_cache_urls(
        "Ontology-Development",
        [github_io.ANNOTATION_GUIDELINES_PATH],
        tag_name="analysis_v0.1.0",
        branch="analysis",
    )

    assert deleted_keys == ["tag-page-key", "file-key"]


def test_create_tag_ref_invalidates_tag_cache(monkeypatch):
    captured = {}

    class _Response:
        def raise_for_status(self):
            return None

    def _fake_post(url, headers, json):
        captured["url"] = url
        captured["json"] = json
        return _Response()

    def _fake_invalidate(repo_name, file_paths, tag_name=None, branch="main"):
        captured["invalidate"] = {
            "repo_name": repo_name,
            "file_paths": file_paths,
            "tag_name": tag_name,
            "branch": branch,
        }

    monkeypatch.setattr(github_io.requests, "post", _fake_post)
    monkeypatch.setattr(github_io, "_invalidate_cache_urls", _fake_invalidate)

    github_io.create_tag_ref(github_io.ONTOLOGY_REPO_NAME, "analysis_v0.1.0", "sha")

    assert captured["json"] == {"ref": "refs/tags/analysis_v0.1.0", "sha": "sha"}
    assert captured["invalidate"] == {
        "repo_name": github_io.ONTOLOGY_REPO_NAME,
        "file_paths": [],
        "tag_name": "analysis_v0.1.0",
        "branch": "main",
    }


def test_extract_changelog_entry_returns_body_for_version():
    changelog = (
        "## 1.13.3 (2026-04-02)\n"
        "first line\n\n"
        "_Uploaded by ontology_team (x@y)_\n\n"
        "## 1.13.2 (2026-04-01)\n"
        "older\n"
    )

    body = github_io.extract_changelog_entry(changelog, "1.13.3")

    assert "first line" in body
    assert "Uploaded by ontology_team" in body
    assert "older" not in body


def test_get_changelog_entry_for_tag_fetches_changelog_and_extracts(monkeypatch):
    captured = {}

    def _fake_get_file_from_tag(repo_name: str, file_path: str, tag: str):
        captured["repo_name"] = repo_name
        captured["file_path"] = file_path
        captured["tag"] = tag
        return (
            "## 1.5.8 (2026-01-01)\nHello\n\n_Uploaded by a (b)_\n\n## 1.5.7 (2025-12-31)\nOld\n",
            "sha-3",
        )

    monkeypatch.setattr(github_io, "_get_file_from_tag", _fake_get_file_from_tag)

    entry = github_io.get_changelog_entry_for_tag(
        github_io.ONTOLOGY_REPO_NAME, "main_v1.5.8"
    )

    assert captured["repo_name"] == github_io.ONTOLOGY_REPO_NAME
    assert captured["file_path"] == github_io.CHANGELOG_FILE
    assert captured["tag"] == "main_v1.5.8"
    assert "Hello" in entry
    assert "Old" not in entry


def test_get_github_headers_uses_cached_installation_token():
    assert github_io._get_github_headers() == {
        "Authorization": "Bearer installation-token",
        "Accept": "application/vnd.github+json",
    }


def test_github_app_auth_fetches_and_caches_installation_token(monkeypatch):
    captured = {}

    class _Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "token": "fresh-token",
                "expires_at": "2026-08-02T12:00:00Z",
            }

    def _fake_post(url, headers, timeout):
        captured["url"] = url
        captured["headers"] = headers
        captured["timeout"] = timeout
        return _Response()

    monkeypatch.setattr(github_io.requests, "post", _fake_post)
    auth = github_io.GitHubAppAuth(
        app_id="app-id",
        installation_id="12345",
        private_key="private-key",
        private_key_path=None,
    )
    monkeypatch.setattr(auth, "_create_app_jwt", lambda: "app-jwt")

    token = auth.installation_token()

    assert token == "fresh-token"
    assert captured["url"].endswith("/app/installations/12345/access_tokens")
    assert captured["headers"]["Authorization"] == "Bearer app-jwt"
    assert auth._installation_token == "fresh-token"
