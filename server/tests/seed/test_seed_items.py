"""The seed's items load and its process definitions are valid, offline.

Every item parses as the kind its folder names; the definitions are canonical and pinned
to each other's current versions; the slice pins nothing from wave 2; the definitions pass
W-12's cross-item checks with the server's step catalogue; every Workflow flattens; data
selectors and labels name what exists.
"""

from __future__ import annotations

import json
import subprocess
import sys
from typing import TYPE_CHECKING

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.definition_rules import (
    DefinitionContext,
    EditedDefinition,
    ResolvedItem,
    require_valid_definitions,
)
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.workflows import WorkflowContent, WorkflowRole
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.seed_files import (
    DIRECTORY_KINDS,
    GUIDELINE_ITEM_ID,
    SEED_DIRECTORY,
    UPCOMING_DIRECTORY,
    content_defaults,
    declared_item_id,
    definitions,
    items_of,
    seed_items,
    term_cards,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.refs import VersionRef


def test_every_seed_item_parses_as_the_kind_of_its_folder() -> None:
    items = seed_items()

    assert [item.path.name for item in items if item.version.kind is not item.kind] == []
    item_ids = [item.version.reference.item_id for item in items]
    assert len(set(item_ids)) == len(item_ids)
    assert {item.kind for item in items} == set(DIRECTORY_KINDS.values())


def test_definitions_are_canonical_and_pinned_to_current_versions() -> None:
    script = SEED_DIRECTORY / "repin.py"

    completed = subprocess.run(  # noqa: S603 - the interpreter running the tests, a checked-in script
        [sys.executable, str(script), "--check"], capture_output=True, text=True, check=False
    )

    assert completed.returncode == 0, completed.stdout


def test_the_slice_pins_only_items_of_the_slice() -> None:
    upcoming_ids = {
        declared_item_id(path.read_bytes())
        for path in UPCOMING_DIRECTORY.rglob("*")
        if path.is_file()
    }
    pinned = {
        reference.split("@")[0]
        for item in seed_items()
        if isinstance(item.version, ProcessItemVersion)
        for reference in _pins_in(item.path.read_text(encoding="utf-8"))
    }

    # An empty side makes the disjointness below true for any tree.
    assert upcoming_ids
    assert pinned
    assert pinned & upcoming_ids == set()
    assert pinned <= {str(reference.item_id) for reference in definitions()}


def _pins_in(text: str) -> list[str]:
    words = text.replace('"', " ").replace(",", " ").split()
    return [word for word in words if "@" in word and len(word.split("@")[-1]) == 40]


def test_definitions_pass_the_cross_item_checks() -> None:
    contents = definitions()
    edited = [
        EditedDefinition(edit_index=index, item_id=reference.item_id, content=content)
        for index, (reference, content) in enumerate(contents.items())
    ]
    existing = {(item.kind, item.version.reference.item_id) for item in seed_items()}

    def resolve(reference: VersionRef) -> ResolvedItem | None:
        content = contents.get(reference)
        return None if content is None else ResolvedItem(kind=content.item_kind, definition=content)

    require_valid_definitions(
        edited,
        DefinitionContext(
            resolve=resolve,
            item_exists=lambda kind, item_id: (kind, item_id) in existing,
            catalogue=ThreadsStepCatalogue(),
            maximum_workflow_depth=content_defaults()["maximum_workflow_depth"],
        ),
    )


def test_every_workflow_flattens_with_its_inputs_first() -> None:
    contents = definitions()
    flat = {
        content.name: flatten_workflow(
            reference, contents.get, maximum_depth=content_defaults()["maximum_workflow_depth"]
        )
        for reference, content in contents.items()
        if isinstance(content, WorkflowContent)
    }

    modelling = flat["Modelling mode: annotate and model"]
    extraction = flat["Extraction mode: extract knowledge"]
    assert [step.key for step in modelling.steps] == [
        "prepare_subject.expand",
        "annotate",
        "review_annotations",
        "propose",
        "check",
        "assistant",
    ]
    assert [step.key for step in extraction.steps] == [
        "prepare_subject.expand",
        "extract",
        "review_extraction",
        "accept",
        "assistant",
    ]
    assert modelling.steps[0].role is WorkflowRole.INPUT
    assert modelling.steps[1].input_bindings == {"expanded": ("prepare_subject.expand", "expanded")}


def test_extraction_is_derived_from_the_modelling_workflow_it_shares_its_preparation_with() -> None:
    """W-13, P-16: extraction records the exact build-out version it was derived from, and runs
    that version's own preparation sub-Workflow."""
    workflows = {
        content.name: (reference, content)
        for reference, content in definitions().items()
        if isinstance(content, WorkflowContent)
    }
    modelling_version, modelling = workflows["Modelling mode: annotate and model"]
    _, extraction = workflows["Extraction mode: extract knowledge"]

    assert extraction.derived_from_workflows == (modelling_version,)
    assert extraction.steps[0] == modelling.steps[0], "the same pinned preparation"


def test_data_selectors_name_seed_items() -> None:
    known = {str(item.version.reference.item_id) for item in seed_items()}
    named: set[str] = set()
    for item in items_of(ProjectItemKind.STEP):
        named |= _floating_items(json.loads(item.path.read_bytes()))

    assert GUIDELINE_ITEM_ID in named
    assert named <= known


def _floating_items(value: JsonValue) -> set[str]:
    """The item IDs of every `{"item": <id>}` selector inside a definition."""
    found: set[str] = set()
    if isinstance(value, dict):
        item = value.get("item")
        if isinstance(item, str) and len(value) == 1:
            found.add(item)
        for child in value.values():
            found |= _floating_items(child)
    elif isinstance(value, list):
        for child in value:
            found |= _floating_items(child)
    return found


def test_every_label_names_classes_of_the_ontology() -> None:
    classes = {card["iri"] for card in term_cards()}
    (label_list,) = items_of(ProjectItemKind.LABEL_LIST)
    assert isinstance(label_list.version, ProcessItemVersion)
    content = label_list.version.content
    assert isinstance(content, LabelListContent)

    assert {iri for label in content.labels for iri in label.ontology_terms} <= classes
