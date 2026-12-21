"""Spec: #287 and the design note's viewer contract (§3): module B names the viewer an item
version's page shows it in, by the version's class and ADR-0032 D8's rule (`show`). DMW's rows:
prompts and skills read as their Markdown, a tool as its script, an artifact as its content, an
ontology module or shapes graph as a data model, and every other version as its stored text, as
the item page showed each before. Fictional content only."""

from __future__ import annotations

import pytest

from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType
from dmw.content.process.datatypes.presentations import (
    ItemViewer,
    PresentationOperation,
    PresentationVia,
    resolve_presentation,
)
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.item_viewers import item_viewer
from dmw.content.project.item_kinds import ProjectItemKind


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
        (ProjectItemKind.LABEL_LIST, ItemViewer.STORED_TEXT),
        (ProjectItemKind.COMPETENCY_QUESTION, ItemViewer.STORED_TEXT),
        (ProjectItemKind.FEW_SHOT_EXAMPLE, ItemViewer.STORED_TEXT),
        (ProjectItemKind.DERIVATION_RULE, ItemViewer.STORED_TEXT),
        (ProjectItemKind.CAPABILITY_OVERRIDES, ItemViewer.STORED_TEXT),
    ],
)
def test_each_kind_shows_in_the_viewer_its_page_showed_it_in(
    kind: ProjectItemKind, viewer: ItemViewer
) -> None:
    assert item_viewer(kind, None).presentation.view is viewer


def test_a_version_with_no_viewer_of_its_own_shows_its_stored_text() -> None:
    shown = item_viewer(ProjectItemKind.COMPETENCY_QUESTION, None)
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
