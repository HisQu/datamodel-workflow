from __future__ import annotations

import importlib

import src.datamodel_workflow.github_io as github_io


def test_local_ontology_override_serves_single_local_tag(monkeypatch, tmp_path):
    ontology_path = tmp_path / "reasoned.ttl"
    ontology_path.write_text("@prefix : <http://example.org/> .\n", encoding="utf-8")
    guidelines_path = tmp_path / "rg_annotation_guidelines.md"
    guidelines_path.write_text("# Local guidelines\n", encoding="utf-8")

    monkeypatch.setenv("LOCAL_ONTOLOGY_PATH", str(ontology_path))
    monkeypatch.setenv("LOCAL_ANNOTATION_GUIDELINES_PATH", str(guidelines_path))
    monkeypatch.setenv("LOCAL_ONTOLOGY_VERSION", "2.0")
    reloaded = importlib.reload(github_io)

    assert reloaded._get_github_tags("Ontology-Development") == [
        {"name": "v2.0", "commit": "local"}
    ]
    assert reloaded.get_processed_ontology_content("2.0") == ontology_path.read_text(
        encoding="utf-8"
    )
    assert reloaded._get_file_from_tag(
        "Ontology-Development",
        reloaded.ONTOLOGY_TTL_PROCESSED,
        "v2.0",
    ) == (ontology_path.read_text(encoding="utf-8"), "local")
    assert reloaded._get_file_from_tag(
        "Ontology-Development",
        reloaded.ANNOTATION_GUIDELINES_PATH,
        "v2.0",
    ) == (guidelines_path.read_text(encoding="utf-8"), "local")
    assert reloaded.get_changelog_entry_for_tag("Ontology-Development", "v2.0") == ""


def test_local_ontology_override_ignores_other_versions(monkeypatch, tmp_path):
    ontology_path = tmp_path / "reasoned.ttl"
    ontology_path.write_text("@prefix : <http://example.org/> .\n", encoding="utf-8")

    monkeypatch.setenv("LOCAL_ONTOLOGY_PATH", str(ontology_path))
    monkeypatch.setenv("LOCAL_ONTOLOGY_VERSION", "2.0")
    reloaded = importlib.reload(github_io)

    assert not reloaded._is_local_ontology_version("1.9")
