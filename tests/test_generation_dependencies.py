from importlib import metadata
from types import SimpleNamespace

from MongoDBAPI.provenance import GenerationDependency

from src.datamodel_workflow import generation_dependencies


def test_build_annotation_dependency_reads_generation_commits(monkeypatch):
    generation_dependencies._get_installed_vcs_commit.cache_clear()

    def fake_distribution(name: str):
        commits = {
            "ner": "ner-full-commit",
            "gta": "gta-full-commit",
        }
        return SimpleNamespace(
            read_text=lambda filename: (
                f'{{"vcs_info": {{"commit_id": "{commits[name]}"}}}}'
                if filename == "direct_url.json"
                else None
            )
        )

    monkeypatch.setattr(metadata, "distribution", fake_distribution)

    assert generation_dependencies.build_annotation_dependency() == {
        "ner_commit": "ner-full-commit",
        "gta_commit": "gta-full-commit",
    }


def test_build_ontology_dependency_reads_all_generation_commits(monkeypatch):
    generation_dependencies._get_installed_vcs_commit.cache_clear()

    def fake_distribution(name: str):
        commits = {
            "ner": "ner-full-commit",
            "opa": "opa-full-commit",
            "gta": "gta-full-commit",
            "haiu": "haiu-full-commit",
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
        "gta_commit": "gta-full-commit",
        "haiu_commit": "haiu-full-commit",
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
            include_gta=True,
            include_haiu=True,
        )
        == {}
    )


def test_serialize_generation_dependency_omits_unset_fields():
    dependency = GenerationDependency(
        ner_commit="ner-full-commit",
        gta_commit="gta-full-commit",
    )

    assert generation_dependencies.serialize_generation_dependency(dependency) == {
        "ner_commit": "ner-full-commit",
        "gta_commit": "gta-full-commit",
    }
    assert generation_dependencies.serialize_generation_dependency(None) is None
