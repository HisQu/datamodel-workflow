"""Spec: every list a shipped project shows holds one current Workflow per name. Johannes,
3 Nov 17:05: "we should have derived workflows replace their earlier versions so that it can be
a new revision with version update not just another workflow"; 23:48: "we don'T show all the
deprecated workflows but the correct new ones ntead, we need to keep it clean and simple".

A redesign is the next version of the item it replaces, or a new item that carries on one its
seed retires (`seed.json` `retired`, which removes the item from the project's tree). It is
never a second Workflow beside its parent, a name marked as a version such as "(new)", a
deprecated Workflow left in place, or a name another current Workflow of the project has in
the same language. A derived Workflow meant to stand beside its parent is listed with its
reason; the list only shrinks. The lists read the project's tree at the library version it
pins, so this holds for a project once its pin reaches these seeds."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Final

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.translations import translated_name
from dmw.content.process.workflows import WorkflowContent
from tests.seed.annual_reports_files import loaded_items

SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
LIBRARY: Final = "library"
PROJECT_LAYERS: Final = {
    LIBRARY: (),
    "rg": ("rg/items", "rg/rg-derived/items", "rg/rg-derived/rg-demo-examples/items"),
    "dmw-process-ontology": ("dmw-process-ontology/items",),
    "text-corpus": ("text-corpus/items",),
}
"""The DMW library and each shipped seed that pins it, with the layers its project loads on
top of the library; RG's demo seed is loaded into RG (rg-demo-examples/README.md)."""
VERSION_MARKER: Final = re.compile(
    r"\((?:new|neu|old|alt|v\d+)\)|\b(?:deprecated|veraltet)\b", re.IGNORECASE
)
BESIDE_THEIR_PARENT: Final = {
    ("Extraction: extract instance data", "Modelling mode: annotate and model"): (
        "a different job built from Modelling mode's shape (F158): it extracts instance data "
        "where Modelling mode changes the data model; it carries on the retired Extraction"
    ),
    ("Extract a regest's instance data (demo)", "Extraction: extract a unit's instance data"): (
        "RG's demo shortcut beside the ranked extraction (Johannes, 3 Nov 13:53: \"just hard "
        'code those examples for a set of demo workflows"; 21:41: "two demo workflows")'
    ),
    ("Extract a regest's instance data (demo)", "Extraction: extract instance data"): (
        "the same demo ends in the one acceptance that Extraction: extract instance data has, "
        'for one regest without a plan (Johannes, 3 Nov 21:41: "including a review step")'
    ),
    (
        "Extract a regest's instance data with the extraction profile",
        "Extract a regest's instance data (demo)",
    ): (
        "the demo with the extraction profile added as a skill, beside the demo it is made "
        'from (Johannes, 30 Nov 14:36: "just the same workflow as the 4 step instance '
        'extraction workflow but with an added skill"; 1 Dec 04:36)'
    ),
    ("Model a new regest entry (demo)", "Modelling mode: annotate and model"): (
        "RG's TBox demo beside Modelling mode: the intent on the start form, without the "
        'steps RG cannot run yet (Johannes, 3 Nov 21:41: "tbox creation on a new regesta")'
    ),
}
"""(derived Workflow, its current parent): why both are listed."""
MOVING_TO_THEIR_PROJECT: Final = {
    ("rg", name): (
        "stage 1 of the library boundary (orchestrator, 14 Dec): RG's own copy beside the "
        "library's original, so RG can start either until the library's next version retires "
        "the original"
    )
    for name in (
        "Build the annotation guideline",
        "Check trigger coverage",
        "Modelling mode: annotate and model",
        "Data modelling, proposed upstream",
    )
}
"""(project, Workflow name): a library Workflow and the project's copy listed together while
the library retires its own; the list only shrinks."""


def _seed_manifest(folder: str) -> dict[str, object]:
    manifest: dict[str, object] = json.loads((SEEDS / folder / "seed.json").read_text("utf-8"))
    return manifest


def _retired(folder: str) -> set[str]:
    entries = _seed_manifest(folder).get("retired", [])
    assert isinstance(entries, list)
    return {str(entry["item_id"]) for entry in entries}


def _current_workflows(project: str) -> dict[str, WorkflowContent]:
    """The project's current Workflows by item ID: the library's and its own layers', less
    what the library's seed and its own retire."""
    layers = [SEEDS / LIBRARY / "items", *(SEEDS / layer for layer in PROJECT_LAYERS[project])]
    retired = _retired(LIBRARY) | (_retired(project) if project != LIBRARY else set())
    return {
        str(item.version.reference.item_id): item.version.content
        for item in loaded_items(*layers)
        if isinstance(item.version, ProcessItemVersion)
        and isinstance(item.version.content, WorkflowContent)
        and str(item.version.reference.item_id) not in retired
    }


def _texts(workflow: WorkflowContent) -> tuple[str, ...]:
    """Its own name and every translation's."""
    return (workflow.name, *(t.name for t in (workflow.translations or {}).values()))


def _shown_names(workflows: dict[str, WorkflowContent]) -> dict[str | None, dict[str, str]]:
    """Each Workflow's name as a list shows it, by the reader's language: the translation's
    where it has one, else its own (`translated_name`); `None` is a language none has."""
    languages: set[str | None] = {None}
    languages |= {language for w in workflows.values() for language in (w.translations or {})}
    return {
        language: {
            item_id: translated_name(workflow.name, workflow.translations, language)
            for item_id, workflow in workflows.items()
        }
        for language in languages
    }


def _pins_the_library(folder: str) -> bool:
    libraries = _seed_manifest(folder).get("libraries", [])
    assert isinstance(libraries, list)
    return {"project": "DMW library"} in libraries


def test_every_shipped_seed_that_pins_the_library_is_checked() -> None:
    pinning = {
        path.parent.name
        for path in SEEDS.glob("*/seed.json")
        if _pins_the_library(path.parent.name)
    }

    assert pinning == set(PROJECT_LAYERS) - {LIBRARY}


def _moving(project: str, current: dict[str, WorkflowContent]) -> set[str]:
    """The project's copies MOVING_TO_THEIR_PROJECT lists, each derived from the current
    library Workflow of its name, by item ID."""
    return {
        item_id
        for item_id, workflow in current.items()
        if (project, workflow.name) in MOVING_TO_THEIR_PROJECT
        and any(
            str(parent.item_id) in current and current[str(parent.item_id)].name == workflow.name
            for parent in workflow.derived_from_workflows
        )
    }


def test_no_two_current_workflows_of_a_project_share_a_name() -> None:
    shared = []
    for project in PROJECT_LAYERS:
        current = _current_workflows(project)
        moving = _moving(project, current)
        assert len(moving) == sum(1 for key in MOVING_TO_THEIR_PROJECT if key[0] == project)
        listed = {item_id: w for item_id, w in current.items() if item_id not in moving}
        for language, names in _shown_names(listed).items():
            holders: dict[str, set[str]] = defaultdict(set)
            for item_id, name in names.items():
                holders[name.casefold()].add(item_id)
            shared += [
                f"{project} ({language}): {name}"
                for name, items in holders.items()
                if len(items) > 1
            ]

    assert shared == []


def test_no_current_workflow_is_named_as_a_version_or_left_deprecated() -> None:
    marked = {
        f"{project}: {name}"
        for project in PROJECT_LAYERS
        for workflow in _current_workflows(project).values()
        for name in _texts(workflow)
        if VERSION_MARKER.search(name) or workflow.lifecycle is not None
    }

    assert marked == set()


def test_a_derived_workflow_carries_its_parent_on_or_says_why_both_are_listed() -> None:
    beside = set()
    for project in PROJECT_LAYERS:
        current = _current_workflows(project)
        moving = _moving(project, current)
        beside |= {
            (workflow.name, current[str(parent.item_id)].name)
            for item_id, workflow in current.items()
            if item_id not in moving
            for parent in workflow.derived_from_workflows
            if str(parent.item_id) != item_id and str(parent.item_id) in current
        }

    assert beside == set(BESIDE_THEIR_PARENT)
    assert all(reason.strip() for reason in BESIDE_THEIR_PARENT.values())
