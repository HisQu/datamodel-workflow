"""Spec: #287 and the design note's viewer contract (§3): module B names the viewer an item
version's page shows it in, by the version's class and ADR-0032 D8's rule (`show`). DMW's rows:
prompts and skills read as their Markdown, a tool as its script, an artifact as its content, an
ontology module or shapes graph as a data model, a competency question in words (C-B5), a label
list as its labels (P-21), and every other version as its stored text. Fictional content only."""

from __future__ import annotations

import pytest

from dmw.content.process import item_viewers
from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType
from dmw.content.process.datatypes.presentations import (
    ItemViewer,
    PresentationOperation,
    PresentationVia,
    resolve_presentation,
)
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.item_classes import KIND_CLASSES
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.item_viewers import item_viewer
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.rdf.terms import Iri
from dmw.kernel.errors import DmwError, ErrorCode


@pytest.mark.parametrize(
    ("kind", "viewer"),
    [
        (ProjectItemKind.PROMPT, ItemViewer.MARKDOWN),
        (ProjectItemKind.SKILL, ItemViewer.MARKDOWN),
        (ProjectItemKind.TOOL, ItemViewer.TOOL_SCRIPT),
        (ProjectItemKind.ARTIFACT, ItemViewer.ARTIFACT_CONTENT),
        (ProjectItemKind.ONTOLOGY_MODULE, ItemViewer.DATA_MODEL),
        (ProjectItemKind.SHAPES, ItemViewer.DATA_MODEL),
        (ProjectItemKind.WORKFLOW, ItemViewer.STORED_TEXT),
        (ProjectItemKind.STEP, ItemViewer.STORED_TEXT),
        (ProjectItemKind.LABEL_LIST, ItemViewer.LABEL_LIST),
        (ProjectItemKind.COMPETENCY_QUESTION, ItemViewer.QUESTION),
        (ProjectItemKind.FEW_SHOT_EXAMPLE, ItemViewer.STORED_TEXT),
        (ProjectItemKind.DERIVATION_RULE, ItemViewer.STORED_TEXT),
        (ProjectItemKind.CAPABILITY_OVERRIDES, ItemViewer.STORED_TEXT),
    ],
)
def test_each_kind_shows_in_the_viewer_built_for_it(
    kind: ProjectItemKind, viewer: ItemViewer
) -> None:
    assert item_viewer(kind, None).presentation.view is viewer


def test_a_version_with_no_viewer_of_its_own_shows_its_stored_text() -> None:
    shown = item_viewer(ProjectItemKind.FEW_SHOT_EXAMPLE, None)
    assert shown.presentation.target == DMWP.term("ItemVersion").value
    assert shown.via is PresentationVia.BASE


@pytest.mark.parametrize("name", ["Bindings", "AnnotationSet", "WorkBoard"])
def test_an_artifact_of_a_schema_with_a_kind_of_its_own_shows_its_content(name: str) -> None:
    """Such a version is its schema's kind, not a curated file (`ARTIFACT_SCHEMA_CLASSES`)."""
    lineage = core_types().lineage(DMWP.term(name).value)
    shown = resolve_presentation(lineage, PresentationOperation.SHOW)
    assert shown is not None
    assert shown.presentation.view is ItemViewer.ARTIFACT_CONTENT


def test_a_step_of_any_kind_shows_its_stored_text() -> None:
    lineage = core_types().lineage(DMWP.term("AgentStepDefinition").value)
    shown = resolve_presentation(lineage, PresentationOperation.SHOW)
    assert shown is not None
    assert shown.presentation.view is ItemViewer.STORED_TEXT


def test_a_curated_file_is_shown_by_its_version_class() -> None:
    notes = ArtifactContent(
        kind="artifact",
        name="Field notes",
        description="A fictional file.",
        media_type=ArtifactMediaType.MARKDOWN,
        schema="markdown",
        derived_from=(),
        content="# Fictional\n",
    )
    shown = item_viewer(ProjectItemKind.ARTIFACT, notes)
    assert shown.presentation.view is ItemViewer.ARTIFACT_CONTENT
    assert shown.via is PresentationVia.OWN


def test_a_version_whose_class_reaches_no_viewer_is_stored_content_dmw_cannot_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spec: S2 review B3 (the orchestrator, 21 Dec): a version no viewer shows is reported as
    stored content DMW cannot read, never shown as some text by default."""
    unknown = {
        **KIND_CLASSES,
        ProjectItemKind.PROMPT: Iri("https://example.invalid/fictional#Note"),
    }
    monkeypatch.setattr(item_viewers, "KIND_CLASSES", unknown)
    with pytest.raises(DmwError) as raised:
        item_viewer(ProjectItemKind.PROMPT, None)
    assert raised.value.code is ErrorCode.STORED_CONTENT_INVALID
