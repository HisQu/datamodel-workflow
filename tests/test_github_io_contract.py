import src.datamodel_workflow.github_io as github_io


def test_get_processed_ontology_content_adds_v_prefix(monkeypatch):
    captured = {}

    def _fake_get_file_from_tag(repo_name: str, file_path: str, tag: str):
        captured["repo_name"] = repo_name
        captured["file_path"] = file_path
        captured["tag"] = tag
        return "ttl-content", "sha-1"

    monkeypatch.setattr(github_io, "_get_file_from_tag", _fake_get_file_from_tag)

    content = github_io.get_processed_ontology_content("1.5.8")

    assert content == "ttl-content"
    assert captured["repo_name"] == github_io.ONTOLOGY_REPO_NAME
    assert captured["file_path"] == github_io.ONTOLOGY_TTL_PROCESSED
    assert captured["tag"] == "v1.5.8"


def test_legacy_processed_ontology_helper_keeps_existing_tag(monkeypatch):
    captured = {}

    def _fake_get_file_from_tag(repo_name: str, file_path: str, tag: str):
        captured["tag"] = tag
        return "ttl-content", "sha-2"

    monkeypatch.setattr(github_io, "_get_file_from_tag", _fake_get_file_from_tag)

    content = github_io._get_processed_ontology_content("v1.5.8")

    assert content == "ttl-content"
    assert captured["tag"] == "v1.5.8"
