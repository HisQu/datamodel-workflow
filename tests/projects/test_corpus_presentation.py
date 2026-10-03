"""Corpus words are configurable presentation, never document identity or authority."""

import pytest
from pydantic import ValidationError

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.projects.config import (
    CorpusPresentationConfig,
    CorpusVocabulary,
    ProjectConfig,
    SectionVocabulary,
)
from datamodel_workflow.runtime.settings.application import load_application_settings
from tests.support.project_settings import command, service


def test_generic_defaults_and_localized_yaml_reload(tmp_path):
    generic = ProjectConfig().corpus_presentation
    assert generic.locales[generic.default_locale].document_singular == "Document"
    assert generic.locales[generic.default_locale].sections.first == "Segment"
    path = tmp_path / "project.yaml"
    path.write_text(
        "project:\n  corpus_adapter: versioned\n  corpus_id: archive\n"
        "  corpus_presentation:\n    default_locale: de\n    locales:\n"
        "      de:\n        corpus_name: Briefe\n"
        "        document_singular: Brief\n        document_plural: Briefe\n"
        "        sections:\n          first: Anrede\n          following: Absatz\n",
        encoding="utf-8",
    )
    settings = load_application_settings(environ={}, config_files=[path])
    words = settings.project.corpus_presentation.locales["de"]
    assert words == CorpusVocabulary(
        corpus_name="Briefe",
        document_singular="Brief",
        document_plural="Briefe",
        sections=SectionVocabulary(first="Anrede", following="Absatz"),
    )
    path.write_text(
        path.read_text(encoding="utf-8").replace("Anrede", "Beginn"), encoding="utf-8"
    )
    assert (
        settings.current().project.corpus_presentation.locales["de"].sections.first
        == "Beginn"
    )
    assert (
        settings.project.corpus_id == settings.current().project.corpus_id == "archive"
    )
    assert (
        ProjectConfig.model_validate_json(settings.project.model_dump_json())
        == settings.project
    )


@pytest.mark.parametrize(
    "value",
    [
        {"locales": {}},
        {"default_locale": "de"},
        {"locales": {"not a locale": {}}},
        {"locales": {"en": {"document_singular": " "}}},
        {"locales": {"en": {"corpus_name": "x" * 121}}},
        {"locales": {"en": {"sections": {"first": "First\nSecond"}}}},
        {"locales": {"en": {"unknown": "label"}}},
        {"id_normalizer": "rg"},
    ],
)
def test_invalid_presentation_rejected_before_use(value):
    with pytest.raises(ValidationError):
        CorpusPresentationConfig.model_validate(value)


@pytest.mark.asyncio
async def test_existing_settings_aggregate_saves_labels_with_history_and_keeps_identity():
    app = service()
    original = await app.mutate(
        "rg", "root", command(), "configuration", ProjectConfig()
    )
    presentation = CorpusPresentationConfig(
        default_locale="de",
        locales={
            "de": CorpusVocabulary(
                corpus_name="Archiv",
                document_singular="Brief",
                document_plural="Briefe",
            )
        },
    )
    candidate = original.state.config.model_copy(
        update={"corpus_presentation": presentation}
    )
    mutation = command(1, "rename-presentation")
    saved = await app.mutate("rg", "root", mutation, "configuration", candidate)
    assert saved.state.config.corpus_presentation == presentation
    assert await app.mutate("rg", "root", mutation, "configuration", candidate) == saved
    assert (
        await app.read("rg", "alice")
    ).state.config.corpus_presentation == presentation
    assert (
        original.state.config.corpus_presentation.locales["en"].document_singular
        == "Document"
    )
    assert [row.sha256 for row in await app.history("rg", "root")] == [
        original.sha256,
        saved.sha256,
    ]
    with pytest.raises(InvalidRequest) as rejected:
        await app.mutate(
            "rg",
            "root",
            command(2, "change-identity"),
            "configuration",
            candidate.model_copy(update={"corpus_id": "other"}),
        )
    assert rejected.value.code == "project.config.identity"
    assert len(app.store.rows) == 2


def test_demo_generated_settings_keep_generic_documents(tmp_path):
    from datamodel_workflow.runtime.demo import write_demo_settings

    path = tmp_path / "project.yaml"
    write_demo_settings(path)
    project = load_application_settings(environ={}, config_files=[path]).project
    assert project.corpus_id == "fictional-demo"
    assert project.corpus_presentation.locales["en"].corpus_name == "Fictional demo"
    assert project.corpus_presentation.locales["en"].document_singular == "Document"
    assert project.corpus_presentation.locales["de"].document_singular == "Dokument"
    assert project.corpus_presentation.locales["de"].sections.following == "Segment"


def test_rg_launcher_seeds_project_vocabulary(tmp_path, monkeypatch):
    from scripts import local_wp2

    monkeypatch.setattr(local_wp2, "RUNTIME", tmp_path)
    local_wp2.prepare_runtime()
    project = load_application_settings(
        environ={}, config_files=[tmp_path / "project.yaml"]
    ).project
    assert project.corpus_presentation.default_locale == "de"
    assert project.corpus_presentation.locales["de"].document_singular == "Petentenvita"
    assert project.corpus_presentation.locales["en"].document_singular == "Regest"
    assert project.corpus_presentation.locales["en"].sections.first == "Header"
    assert project.corpus_id == "rg"
