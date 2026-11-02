"""The annual-reports seed's items load and its process definitions are valid, offline.

Every item of both layers parses as the kind its folder names; the definitions are
canonical and pinned to current versions; the reused MVP 1 items are copies of MVP 1's
files with their own item IDs, or named adaptations; the starter holds none of what the
demo makes live; the definitions pass W-12's cross-item checks with the server's step
catalogue, the starter alone and with the prepared layer loaded on top; every Workflow
flattens as the demo script expects; the extraction states instance data and records the
modelling Workflow it was derived from; selectors and labels name what exists.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_rules import (
    DefinitionContext,
    EditedDefinition,
    ResolvedItem,
    require_valid_definitions,
)
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.steps import AgentStepDefinition, HumanStepDefinition, StepContent
from dmw.content.process.workflows import StepUse, WorkflowContent, WorkflowRole
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import (
    CHECKLIST_ITEM_ID,
    GLOSSARY_ITEM_ID,
    LABEL_LIST_ITEM_ID,
    MVP_1_ITEMS_DIRECTORY,
    PREPARED_DIRECTORY,
    REPLACED_BY_PREPARED,
    SEED_DIRECTORY,
    STARTER_DIRECTORY,
    TRIGGER_PHRASE,
    definitions_of,
    layer_file,
    layer_items,
    loaded_items,
    term_cards,
)
from tests.seed.seed_files import DIRECTORY_KINDS, SeedItem, content_defaults, declared_item_id

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

REUSED_UNCHANGED: Final = (
    "tools/render_annotation_guideline.mjs",
    "skills/ontology-lookup.md",
    "skills/dmw-authoring.md",
    "artifacts/annotation-guideline.md",
    "artifacts/process-formats.md",
    "prompts/assistant.md",
    "steps/assistant.json",
    "steps/describe-request.json",
    "steps/run-checks.json",
    "steps/decide-questions.json",
    "workflows/improve-this-process.json",
)
"""MVP 1's items as they are, as copies with their own item IDs: an item ID is unique on a
server (content D-3), so both examples load into one server."""
REUSED_ADAPTED: Final = (
    "artifacts/modelling-conventions.md",
    "prompts/draft-competency-questions.md",
    "steps/draft-competency-questions.json",
    "workflows/draft-competency-questions.json",
    "steps/render-guideline.json",
    "workflows/build-annotation-guideline.json",
)
"""MVP 1's items as new versions for this project: its domain, label list and annotation
properties, or a new version of an item they pin."""
LIVE_ONLY_KINDS: Final = frozenset(
    {
        ProjectItemKind.ONTOLOGY_MODULE,
        ProjectItemKind.SHAPES,
        ProjectItemKind.COMPETENCY_QUESTION,
        ProjectItemKind.FEW_SHOT_EXAMPLE,
    }
)
"""The model is made live in the demo (step 4); the starter brings none of it."""


def _item_ids(items: tuple[SeedItem, ...]) -> list[str]:
    return [str(item.version.reference.item_id) for item in items]


@pytest.mark.parametrize(
    "layer", [STARTER_DIRECTORY, PREPARED_DIRECTORY], ids=["starter", "prepared"]
)
def test_every_item_parses_as_the_kind_of_its_folder(layer: Path) -> None:
    items = layer_items(layer)

    assert [item.path.name for item in items if item.version.kind is not item.kind] == []
    assert len(set(_item_ids(items))) == len(items)


def test_the_layers_share_only_the_placeholders_the_prepared_layer_fills() -> None:
    shared = set(_item_ids(layer_items(STARTER_DIRECTORY))) & set(
        _item_ids(layer_items(PREPARED_DIRECTORY))
    )

    assert shared == REPLACED_BY_PREPARED
    assert {item.kind for item in loaded_items(STARTER_DIRECTORY, PREPARED_DIRECTORY)} == set(
        DIRECTORY_KINDS.values()
    )


def test_definitions_are_canonical_and_pinned_to_current_versions() -> None:
    script = SEED_DIRECTORY / "repin.py"

    completed = subprocess.run(  # noqa: S603 - the interpreter running the tests, a checked-in script
        [sys.executable, str(script), "--check"], capture_output=True, text=True, check=False
    )

    assert completed.returncode == 0, completed.stdout


def test_reused_items_are_mvp_1_files_or_named_adaptations() -> None:
    mvp_1_ids = {
        declared_item_id(path.read_bytes())
        for path in MVP_1_ITEMS_DIRECTORY.rglob("*")
        if path.is_file()
    }
    shared = {
        item.path.relative_to(layer).as_posix()
        for layer in (STARTER_DIRECTORY, PREPARED_DIRECTORY)
        for item in layer_items(layer)
        if str(item.version.reference.item_id) in mvp_1_ids
    }
    copies = {
        declared_item_id(layer_file(STARTER_DIRECTORY, relative)): declared_item_id(
            (MVP_1_ITEMS_DIRECTORY / relative).read_bytes()
        )
        for relative in (*REUSED_UNCHANGED, *REUSED_ADAPTED)
    }

    assert shared == set(), "found loading both examples into one server (2026-10-19)"
    for relative in REUSED_UNCHANGED:
        assert _without_ids_and_pins(layer_file(STARTER_DIRECTORY, relative), copies) == (
            _without_ids_and_pins((MVP_1_ITEMS_DIRECTORY / relative).read_bytes(), {})
        )
    adapted_ids = {
        declared_item_id(layer_file(STARTER_DIRECTORY, relative)) for relative in REUSED_ADAPTED
    }
    for relative in REUSED_ADAPTED:
        file = layer_file(STARTER_DIRECTORY, relative)
        adapted = _without_ids_and_pins(file, copies)
        original = _without_ids_and_pins((MVP_1_ITEMS_DIRECTORY / relative).read_bytes(), {})
        pins_an_adaptation = any(
            f"{item_id}@" in file.decode() for item_id in adapted_ids - {declared_item_id(file)}
        )
        assert adapted != original or pins_an_adaptation, relative


def _without_ids_and_pins(content: bytes, copies: dict[str, str]) -> str:
    """The file with each copy's ID replaced by its MVP 1 original's, and version pins
    blanked: a pin names a blob, which differs once an ID inside the pinned file does."""
    text = content.decode("utf-8")
    for copy, original in copies.items():
        text = text.replace(copy, original)
    return re.sub(r"@[0-9a-f]{40}", "@<pin>", text)


def test_the_starter_holds_nothing_the_demo_makes_live() -> None:
    starter = layer_items(STARTER_DIRECTORY)
    by_id = {str(item.version.reference.item_id): item for item in starter}

    assert {item.kind for item in starter} & LIVE_ONLY_KINDS == set()
    assert GLOSSARY_ITEM_ID not in by_id
    labels = by_id[LABEL_LIST_ITEM_ID].version
    assert isinstance(labels, ProcessItemVersion)
    assert isinstance(labels.content, LabelListContent)
    assert [label.ontology_terms for label in labels.content.labels] == [()]
    checklist = by_id[CHECKLIST_ITEM_ID].version
    assert isinstance(checklist, ProcessItemVersion)
    assert isinstance(checklist.content, ArtifactContent)
    assert checklist.content.content == {"items": []}


@pytest.mark.parametrize(
    "layers",
    [(STARTER_DIRECTORY,), (STARTER_DIRECTORY, PREPARED_DIRECTORY)],
    ids=["starter", "starter-and-prepared"],
)
def test_definitions_pass_the_cross_item_checks(layers: tuple[Path, ...]) -> None:
    items = loaded_items(*layers)
    contents = definitions_of(items)
    edited = [
        EditedDefinition(edit_index=index, item_id=reference.item_id, content=content)
        for index, (reference, content) in enumerate(contents.items())
    ]
    existing = {(item.kind, item.version.reference.item_id) for item in items}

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


def test_every_workflow_flattens_as_the_demo_script_expects() -> None:
    contents = definitions_of(loaded_items(STARTER_DIRECTORY, PREPARED_DIRECTORY))
    flat = {
        content.name: flatten_workflow(
            reference, contents.get, maximum_depth=content_defaults()["maximum_workflow_depth"]
        )
        for reference, content in contents.items()
        if isinstance(content, WorkflowContent)
    }

    def keys(name: str) -> list[str]:
        return [step.key for step in flat[name].steps]

    assert keys("Ingest a report") == ["choose_report", "convert_report", "check_findings"]
    assert keys("Map a report") == ["map_report", "review_map"]
    assert keys("Link disclosures across parts and years") == [
        "gather",
        "decide",
        "propose_links",
        "check",
    ]
    assert keys("Find intangible disclosures") == [
        "candidates.find",
        "annotate",
        "review_annotations",
        "propose",
        "check",
        "assistant",
    ]
    analyse = flat["Analyse a chapter"]
    assert keys("Analyse a chapter") == [
        "find.candidates.find",
        "find.annotate",
        "find.review_annotations",
        "find.propose",
        "find.check",
        "find.assistant",
        "gather",
        "decide",
        "propose_links",
        "check",
    ]
    assert analyse.steps[0].role is WorkflowRole.INPUT
    assert analyse.steps[1].input_bindings == {"candidates": ("find.candidates.find", "candidates")}
    assert analyse.steps[6].input_bindings == {"annotations": ("find.review_annotations", "result")}
    extract = flat["Extract disclosures"]
    assert keys("Extract disclosures") == [
        "candidates.find",
        "extract",
        "review_extraction",
        "accept",
        "assistant",
    ]
    assert [step.input_bindings for step in extract.steps[1:4]] == [
        {"candidates": ("candidates.find", "candidates")},
        {"instance_data": ("extract", "result")},
        {"result": ("review_extraction", "result")},
    ]


def test_extract_disclosures_states_instance_data_derived_from_the_modelling_workflow() -> None:
    """D27 (Johannes, 26 Oct 2026), spec row E2, W-13, P-16: the extraction writes instance data
    through `submit_instance_data` alone, a person reviews it and a curator accepts it; it
    records the exact modelling Workflow version it was derived from and selects its passages
    with that version's own candidates sub-Workflow."""
    contents = definitions_of(loaded_items(STARTER_DIRECTORY, PREPARED_DIRECTORY))
    workflows = {
        content.name: (reference, content)
        for reference, content in contents.items()
        if isinstance(content, WorkflowContent)
    }
    modelling_version, modelling = workflows["Find intangible disclosures"]
    _, extraction = workflows["Extract disclosures"]
    steps = {
        step.key: contents[VersionRef.parse(str(step.step))]
        for step in extraction.steps
        if isinstance(step, StepUse)
    }

    assert extraction.derived_from_workflows == (modelling_version,)
    assert extraction.steps[0] == modelling.steps[0], "the same pinned candidates sub-Workflow"
    extract = steps["extract"]
    assert isinstance(extract, StepContent)
    assert isinstance(extract.definition, AgentStepDefinition)
    assert extract.definition.output.kind == "instance_data"
    writing = set(extract.definition.tools.dmw) - {
        "read_source_text",
        "read_term_cards",
        "search_ontology_terms",
    }
    assert writing == {"submit_instance_data"}
    responses = {
        key: step.definition.response.model_dump(include={"kind", "input"})
        for key, step in steps.items()
        if isinstance(step, StepContent) and isinstance(step.definition, HumanStepDefinition)
    }
    assert responses == {
        "review_extraction": {"kind": "review_output", "input": "instance_data"},
        "accept": {"kind": "decide_results", "input": "result"},
    }


def test_link_steps_are_the_same_versions_in_both_workflows_that_use_them() -> None:
    contents = definitions_of(loaded_items(STARTER_DIRECTORY, PREPARED_DIRECTORY))
    workflows = {
        content.name: content
        for content in contents.values()
        if isinstance(content, WorkflowContent)
    }

    def pinned(name: str) -> dict[str, str]:
        return {
            step.key: str(step.step if isinstance(step, StepUse) else step.workflow)
            for step in workflows[name].steps
        }

    linking = pinned("Link disclosures across parts and years")
    analysing = pinned("Analyse a chapter")
    assert {key: analysing[key] for key in linking} == linking


@pytest.mark.parametrize(
    "layers",
    [(STARTER_DIRECTORY,), (STARTER_DIRECTORY, PREPARED_DIRECTORY)],
    ids=["starter", "starter-and-prepared"],
)
def test_data_selectors_name_items_that_are_loaded(layers: tuple[Path, ...]) -> None:
    items = loaded_items(*layers)
    known = set(_item_ids(items))
    named: set[str] = set()
    for item in items:
        if item.kind is ProjectItemKind.STEP:
            named |= _floating_items(json.loads(item.path.read_bytes()))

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


def test_every_label_names_a_class_and_category_labels_have_trigger_phrases() -> None:
    cards = {str(card["iri"]): card for card in term_cards()}
    (label_list,) = [
        item for item in layer_items(PREPARED_DIRECTORY) if item.kind is ProjectItemKind.LABEL_LIST
    ]
    assert isinstance(label_list.version, ProcessItemVersion)
    content = label_list.version.content
    assert isinstance(content, LabelListContent)

    assert len(content.labels) == 13
    assert {iri for label in content.labels for iri in label.ontology_terms} <= set(cards)
    without_triggers = [
        label.key
        for label in content.labels
        for iri in label.ontology_terms
        if not _annotation_texts(cards[iri], TRIGGER_PHRASE)
    ]
    assert without_triggers == ["figure"]


def _annotation_texts(card: dict[str, JsonValue], property_iri: str) -> list[JsonValue]:
    annotations = card["annotations"]
    assert isinstance(annotations, dict)
    texts = annotations[property_iri]
    assert isinstance(texts, list)
    return texts
