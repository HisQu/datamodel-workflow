"""The RG project seed (`server/seed/rg`): MVP 1's generic process items with RG IDs, bound
to v1's real artifacts. No RG text is in this file.

The copies are MVP 1's files apart from item IDs and pins (derive.py --check); every item
parses as the kind of its folder; the definitions pass W-12's cross-item checks; every
label names a class of the core ontology modules; the historians' taxonomy is a reference
nothing binds; seed.json names the folders the loader reads.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph

from dmw.content.model.project_items import ProcessItemVersion
from dmw.content.process.definition_checks import (
    DefinitionContext,
    EditedDefinition,
    ResolvedItem,
    require_valid_definitions,
)
from dmw.content.process.label_lists import LabelListContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.seeding import read_process_seed
from dmw.seeding.saved_runs import read_saved_run
from dmw.threads import RecordedThread
from dmw.threads.domain.recording_mapping import entries_as_recorded, require_recorded_digests
from dmw.threads.preparation.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import definitions_of, loaded_items
from tests.seed.seed_files import content_defaults

if TYPE_CHECKING:
    from dmw.kernel.refs import VersionRef

SEED_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "seed" / "rg"
ITEMS: Final = SEED_DIRECTORY / "items"
RG_DERIVED_ITEMS: Final = SEED_DIRECTORY / "rg-derived" / "items"
TAXONOMY_ITEM_ID: Final = "01a15813-fcfe-71bb-91fa-90466cbea31c"
OWL_CLASS: Final = pyoxigraph.NamedNode("http://www.w3.org/2002/07/owl#Class")
RDF_TYPE: Final = pyoxigraph.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")


def test_copies_are_mvp_1_items_with_rg_ids_and_every_definition_is_pinned() -> None:
    completed = subprocess.run(  # noqa: S603 - the interpreter running the tests, a checked-in script
        [sys.executable, str(SEED_DIRECTORY / "derive.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
    provenance = json.loads((SEED_DIRECTORY / "derived-items.json").read_bytes())
    derived = {entry["file"] for entry in provenance["items"]}
    copied = set(_toml_list(SEED_DIRECTORY / "derivation.toml", "copied"))
    assert derived == {f"items/{path}" for path in copied}


def test_the_loader_reads_both_folders_as_one_layer_and_every_item_parses() -> None:
    seed = read_process_seed(SEED_DIRECTORY)

    assert [layer.name for layer in seed.layers] == ["items"]
    assert seed.corpus is not None
    assert seed.corpus.name == "Repertorium Germanicum"
    assert seed.corpus.documents_json_lines is None, "RG text is loaded at seed time"
    on_disk = {
        path for folder in (ITEMS, RG_DERIVED_ITEMS) for path in folder.rglob("*") if path.is_file()
    }
    assert {item.path for item in seed.items} == on_disk


def test_definitions_pass_the_cross_item_checks() -> None:
    items = loaded_items(ITEMS, RG_DERIVED_ITEMS)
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


def test_every_label_names_a_class_of_the_core_modules() -> None:
    store = pyoxigraph.Store()
    for module in sorted((ITEMS / "ontology-modules").glob("*.ttl")):
        store.load(module.read_bytes(), format=pyoxigraph.RdfFormat.TURTLE)
    classes = {
        quad.subject.value
        for quad in store.quads_for_pattern(None, RDF_TYPE, OWL_CLASS)
        if isinstance(quad.subject, pyoxigraph.NamedNode)
    }
    label_lists = [
        item.version.content
        for item in loaded_items(ITEMS, RG_DERIVED_ITEMS)
        if isinstance(item.version, ProcessItemVersion) and item.kind is ProjectItemKind.LABEL_LIST
    ]

    assert len(label_lists) == 1
    label_list = label_lists[0]
    assert isinstance(label_list, LabelListContent)
    assert len(label_list.labels) == 9
    for label in label_list.labels:
        assert set(label.ontology_terms) <= classes, label.key


def test_the_historians_taxonomy_is_a_reference_nothing_binds() -> None:
    files = [
        path
        for folder in (ITEMS, RG_DERIVED_ITEMS)
        for path in folder.rglob("*")
        if path.is_file() and path.name != "historians-taxonomy.md"
    ]

    assert all(TAXONOMY_ITEM_ID not in path.read_text(encoding="utf-8") for path in files)


def _toml_list(path: Path, key: str) -> list[str]:
    value = tomllib.loads(path.read_text(encoding="utf-8"))[key]
    assert isinstance(value, list)
    return [str(member) for member in value]


def test_the_saved_runs_are_whole_recordings_with_their_change_sets() -> None:
    seed = read_process_seed(SEED_DIRECTORY)

    assert [run.thread["title"] for run in seed.saved_runs] == [
        "Build the annotation guideline (RG core labels)",
    ]
    for run in seed.saved_runs:
        recording = RecordedThread.model_validate(run.thread)
        require_recorded_digests(entries_as_recorded(recording))
        replayed = {change_set.recorded_change_set_id for change_set in run.change_sets}
        assert set(recording.change_set_ids) <= replayed
        assert {document.key for document in recording.documents} == set(run.corpus_keys)


def test_the_campaign_runs_waiting_for_the_library_carry_no_generic_items() -> None:
    """The RG seed holds no copies of generic items (ADR-0021): the campaign's runs carry
    only RG data (ontology modules, few-shot examples, competency questions), and the seed
    does not load them until the library brings the generic versions they ran on."""
    folder = SEED_DIRECTORY / "rg-derived" / "saved-runs-after-library"
    runs = [
        read_saved_run(path.read_bytes(), shown_as=path.name)
        for path in sorted(folder.glob("*.json"))
    ]
    assert len(runs) == 6
    kinds = {
        item.kind for run in runs for change_set in run.change_sets for item in change_set.items
    }
    assert kinds <= {"ontology_module", "few_shot_example", "competency_question"}
    assert (
        json.loads((SEED_DIRECTORY / "seed.json").read_bytes())["saved_runs"]
        == "rg-derived/saved-runs"
    )
