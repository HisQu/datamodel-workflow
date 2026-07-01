from importlib import metadata
from types import SimpleNamespace

from src.datamodel_workflow import generation_dependencies


def test_build_annotation_dependency_reads_ner_commit(monkeypatch):
    generation_dependencies._get_installed_vcs_commit.cache_clear()

    def fake_distribution(name: str):
        assert name == "ner"
        return SimpleNamespace(
            read_text=lambda filename: (
                '{"vcs_info": {"commit_id": "ner-full-commit"}}'
                if filename == "direct_url.json"
                else None
            )
        )

    monkeypatch.setattr(metadata, "distribution", fake_distribution)

    assert generation_dependencies.build_annotation_dependency() == {
        "ner_commit": "ner-full-commit"
    }


def test_build_ontology_dependency_reads_ner_and_opa_commits(monkeypatch):
    generation_dependencies._get_installed_vcs_commit.cache_clear()

    def fake_distribution(name: str):
        commits = {
            "ner": "ner-full-commit",
            "opa": "opa-full-commit",
        }
        return SimpleNamespace(
            read_text=lambda filename: (
                f'{{"vcs_info": {{"commit_id": "{commits[name]}"}}}}'
                if filename == "direct_url.json"
                else None
            )
        )

    monkeypatch.setattr(metadata, "distribution", fake_distribution)

    assert generation_dependencies.build_ontology_dependency() == {
        "ner_commit": "ner-full-commit",
        "opa_commit": "opa-full-commit",
    }


def test_build_generation_dependency_omits_missing_metadata(monkeypatch):
    generation_dependencies._get_installed_vcs_commit.cache_clear()

    def fake_distribution(name: str):
        if name == "ner":
            raise metadata.PackageNotFoundError
        return SimpleNamespace(read_text=lambda filename: None)

    monkeypatch.setattr(metadata, "distribution", fake_distribution)

    assert (
        generation_dependencies.build_generation_dependency(
            include_ner=True,
            include_opa=True,
        )
        == {}
    )
