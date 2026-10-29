"""The RG project seed (`server/seed/rg`): RG's own data and its bindings, pinning the DMW
library (`server/seed/library`) for every generic process item (ADR-0021, PG-5). No RG text
is in this file.

The seed holds no generic item; every item parses as the kind of its folder; the
definitions pass W-12's cross-item checks; every label names a term the ontology modules
declare; nothing names the old core, which left the model without a bridge (ontology move,
phase 3); the historians' taxonomy is read only as a reference vocabulary; the saved runs
are whole recordings, and every item version they name is in the library seed or in RG's
own items, history or recorded revisions, so they import on a fresh server.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.content.domain.document_keys import keys_written
from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.domain.segmentation import SegmentationConfiguration
from dmw.content.process.definition_rules import (
    DefinitionContext,
    EditedDefinition,
    ResolvedItem,
    require_valid_definitions,
)
from dmw.content.process.label_lists import LabelListContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent
from dmw.content.term_alignment.upstream_modules import (
    UPSTREAM_MODULES_ROLE,
    UPSTREAM_MODULES_SCHEMA,
    UpstreamModules,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import read_process_seed
from dmw.seeding.saved_runs import SavedRun
from dmw.threads import RecordedThread
from dmw.threads.domain.recording_mapping import entries_as_recorded, require_recorded_digests
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import definitions_of, loaded_items
from tests.seed.seed_files import content_defaults

if TYPE_CHECKING:
    from dmw.kernel.refs import VersionRef
    from dmw.seeding import ProcessSeed
    from dmw.seeding.change_set_history import ChangeSetHistory

SEED_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "seed" / "rg"
LIBRARY_DIRECTORY: Final = SEED_DIRECTORY.parent / "library"
ITEMS: Final = SEED_DIRECTORY / "items"
RG_DERIVED_ITEMS: Final = SEED_DIRECTORY / "rg-derived" / "items"
TAXONOMY_ITEM_ID: Final = "01a15813-fcfe-71bb-91fa-90466cbea31c"
REFERENCE_VOCABULARIES_ITEM_ID: Final = "01a158e4-8b48-7344-8c09-037d18764b34"
DATA_KINDS: Final = frozenset(
    {
        ProjectItemKind.ONTOLOGY_MODULE,
        ProjectItemKind.SHAPES,
        ProjectItemKind.COMPETENCY_QUESTION,
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        ProjectItemKind.LABEL_LIST,
        ProjectItemKind.ARTIFACT,
        ProjectItemKind.CAPABILITY_OVERRIDES,
    }
)
"""What a project holds besides its bindings and its own processes: data."""
RG_PROCESS_KINDS: Final = frozenset(
    {ProjectItemKind.WORKFLOW, ProjectItemKind.STEP, ProjectItemKind.TOOL}
)
"""RG's own processes, which no other project needs: updating its source and presenting its
regests (F63). Everything else comes from the DMW library."""
OWL_CLASS: Final = pyoxigraph.NamedNode("http://www.w3.org/2002/07/owl#Class")
OWL_NAMED_INDIVIDUAL: Final = pyoxigraph.NamedNode("http://www.w3.org/2002/07/owl#NamedIndividual")
OLD_CORE_NAMESPACE: Final = "https://hisqu.de/ontology#"
NAMING_THE_OLD_CORE: Final = frozenset({"modelling-conventions.md"})
"""The conventions name the old namespace only to forbid it."""
RDF_TYPE: Final = pyoxigraph.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
DANIELS_COMMIT: Final = "946e76d4e2723184f05eb52eecf8fa79cfe29f19"
VERSION_REFERENCE: Final = re.compile(
    r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})@([0-9a-f]{40})"
)


# The tests share one parse of the bundle, so they share one worker: its saved runs alone
# are 4.5 MB of JSON. A test that changes a part copies it first.
pytestmark = pytest.mark.xdist_group("rg_seed")


@pytest.fixture(scope="module")
def seed() -> ProcessSeed:
    """The RG seed as the loader reads it."""
    return read_process_seed(SEED_DIRECTORY)


@pytest.fixture(scope="module")
def library() -> ProcessSeed:
    """The DMW library seed RG pins."""
    return read_process_seed(LIBRARY_DIRECTORY)


def _blob(text: str) -> str:
    content = text.encode()
    return hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()


def test_the_seed_holds_rg_data_and_bindings_and_pins_the_library(
    seed: ProcessSeed, library: ProcessSeed
) -> None:
    assert {item.kind for item in seed.items} <= DATA_KINDS | RG_PROCESS_KINDS
    assert not {item.file.item_id for item in seed.items} & {
        item.file.item_id for item in library.items
    }
    # The server installs the DMW library; RG's own processes are RG's items (F63).
    assert [(library.project, library.seed) for library in seed.libraries] == [
        ("DMW library", None),
    ]
    bindings = [
        item.file.content
        for item in seed.items
        if isinstance(item.file.content, ArtifactContent)
        and item.file.content.schema_name == BINDINGS_SCHEMA
    ]
    assert len(bindings) == 1
    assert bindings[0].content["libraries"] == {}, "the loader pins the library"  # type: ignore[index, call-overload]


def test_the_loader_reads_both_folders_as_one_layer_and_every_item_parses(
    seed: ProcessSeed,
) -> None:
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


def test_every_label_names_a_term_the_ontology_modules_declare() -> None:
    """A class, or one of RGO's roles and value individuals (`rgo:petitioner`,
    `rgo:vacancy-by-death`); a label RGO has no term for names none (phase 3)."""
    store = pyoxigraph.Store()
    for folder in (ITEMS, RG_DERIVED_ITEMS):
        for module in sorted((folder / "ontology-modules").glob("*.ttl")):
            store.load(module.read_bytes(), format=pyoxigraph.RdfFormat.TURTLE)
    declared = {
        quad.subject.value
        for kind in (OWL_CLASS, OWL_NAMED_INDIVIDUAL)
        for quad in store.quads_for_pattern(None, RDF_TYPE, kind)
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
    assert len(label_list.labels) >= 9, "v1's nine core labels and the campaign's"
    for label in label_list.labels:
        assert set(label.ontology_terms) <= declared, label.key


def test_the_model_is_daniels_pinned_modules_and_nothing_names_the_old_core(
    seed: ProcessSeed,
) -> None:
    """Daniel Motz's six modules enter unchanged, each pinned in the artifact bound to
    `upstream_modules` (OM-P-2) by one commit for all (RGO is one ontology in four files),
    its source digest and its item's digest, and they are the whole model. The old core left
    without a bridge; its versions stay in the history (phase 3)."""
    artifacts = {
        str(item.file.item_id): item.file.content
        for item in seed.items
        if isinstance(item.file.content, ArtifactContent)
    }
    (bindings,) = (a for a in artifacts.values() if a.schema_name == BINDINGS_SCHEMA)
    pins = artifacts[bindings.content["roles"][UPSTREAM_MODULES_ROLE]]  # type: ignore[index, call-overload]
    modules = {
        str(item.file.item_id): item.path
        for item in seed.items
        if item.kind is ProjectItemKind.ONTOLOGY_MODULE
    }

    assert pins.schema_name == UPSTREAM_MODULES_SCHEMA
    pinned = UpstreamModules.model_validate(pins.content).modules
    assert {pin.commit for pin in pinned} == {DANIELS_COMMIT}
    assert len(pinned) == 6
    assert {pin.module for pin in pinned} == modules.keys()
    for pin in pinned:
        stored = (SEED_DIRECTORY / modules[pin.module]).read_bytes()
        assert hashlib.sha256(stored).hexdigest() == pin.item_sha256, pin.path
        # Upstream's files have LF line ends; a CR in a literal came from a checkout.
        assert b"\\r" not in stored, pin.path
    # A renamed folder would leave nothing to scan, and the subset check below would pass.
    assert ITEMS.is_dir()
    assert RG_DERIVED_ITEMS.is_dir()
    naming_the_old_core = {
        path.name
        for folder in (ITEMS, RG_DERIVED_ITEMS)
        for path in folder.rglob("*")
        if path.is_file() and OLD_CORE_NAMESPACE in path.read_text(encoding="utf-8")
    }
    assert naming_the_old_core <= NAMING_THE_OLD_CORE


def test_the_historians_taxonomy_is_read_only_as_a_reference_vocabulary() -> None:
    naming = {
        path.name
        for folder in (ITEMS, RG_DERIVED_ITEMS)
        for path in folder.rglob("*")
        if path.is_file()
        and path.name != "historians-taxonomy.md"
        and TAXONOMY_ITEM_ID in path.read_text(encoding="utf-8")
    }

    assert naming == {"reference-vocabularies.json"}


def test_the_saved_runs_are_whole_recordings_with_their_change_sets(seed: ProcessSeed) -> None:
    runs = [run for run in seed.saved_runs if isinstance(run, SavedRun)]

    assert len(runs) == len(seed.saved_runs) == 6
    for run in runs:
        recording = RecordedThread.model_validate(run.thread)
        require_recorded_digests(entries_as_recorded(recording))
        replayed = {change_set.recorded_change_set_id for change_set in run.change_sets}
        assert set(recording.change_set_ids) <= replayed
        assert {document.key for document in recording.documents} == set(run.corpus_keys)


def test_a_saved_run_with_a_digest_in_the_old_form_is_refused(seed: ProcessSeed) -> None:
    """Q-133: recorded JSON digests are `sha256-jcs:`. One written before the migration
    (`sha256:`, even over the same bytes) is refused as an invalid entry, never compared."""
    run = next(run for run in seed.saved_runs if isinstance(run, SavedRun))
    thread = json.loads(compact_json_text(run.thread))
    entry = next(e for e in thread["entries"] if e["payload"]["kind"] == "tool_turn_requested")
    current = entry["payload"]["run"]["run_digest"]
    assert current.startswith("sha256-jcs:")
    entry["payload"]["run"]["run_digest"] = current.replace("sha256-jcs:", "sha256:")

    with pytest.raises(DmwError) as refused:
        entries_as_recorded(RecordedThread.model_validate(thread))
    assert refused.value.details["rule"] == "valid entry"


def test_no_saved_run_merges_a_change_set_the_history_lacks(seed: ProcessSeed) -> None:
    """The loader replays the history before the items and finds a saved run's change set
    there by its replay title. One it did not find would be merged again with `replace` on
    top of the final items (run 01's guideline over the rebuilt one, say)."""
    in_history = {
        change_set.replay_title for history in seed.history for change_set in history.change_sets
    }
    merged = {
        change_set.replay_title
        for run in seed.saved_runs
        if isinstance(run, SavedRun)
        for change_set in run.change_sets
        if change_set.merged
    }

    assert merged
    assert merged - in_history == set()


def test_every_item_version_a_saved_run_names_is_in_a_seed(
    seed: ProcessSeed, library: ProcessSeed
) -> None:
    """The versions a run read resolve on a fresh server: generic ones in the library seed,
    RG's in its items, its history or a change set's recorded revisions (PG-5)."""
    seeded = {
        (str(item.file.item_id), item.blob) for item in (*seed.items, *library.items)
    } | _history_versions((*seed.history, *library.history))
    replayed: set[tuple[str, str]] = set()
    named: set[tuple[str, str]] = set()
    item_ids = {item_id for item_id, _blob in seeded}
    for run in seed.saved_runs:
        assert isinstance(run, SavedRun)
        for change_set in run.change_sets:
            for items in (*(revision.items for revision in change_set.revisions), change_set.items):
                replayed |= {(item.item_id, _blob(item.file)) for item in items if item.file}
        named |= {
            (item_id, version)
            for item_id, version in VERSION_REFERENCE.findall(compact_json_text(run.thread))
            if item_id in item_ids
        }

    assert named - seeded - replayed == set()


def _history_versions(histories: tuple[ChangeSetHistory, ...]) -> set[tuple[str, str]]:
    return {
        (item.item_id, _blob(item.file))
        for history in histories
        for change_set in history.change_sets
        for items in (*(revision.items for revision in change_set.revisions), change_set.items)
        for item in items
        if item.file is not None
    }


def test_rg_writes_its_entry_keys_short_as_volume_and_entry() -> None:
    """Johannes, 29 Oct: "switch seemless between 10300058 and 3/58", as v1 did: RG's corpus
    configuration declares the short form, so no code knows RG's spelling (FR-CORPUS-1)."""
    configuration = SegmentationConfiguration.model_validate(
        json.loads((SEED_DIRECTORY / "corpus" / "segmentation.json").read_text(encoding="utf-8"))
    )
    assert keys_written("3/58", configuration.key_forms) == ("3/58", "10300058")
    assert keys_written("10/1", configuration.key_forms) == ("10/1", "11000001")
