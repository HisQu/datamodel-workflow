"""The RG project seed (`server/seed/rg`): RG's own data and its bindings, pinning the DMW
library (`server/seed/library`) for every generic process item (ADR-0021, PG-5). No RG text
is in this file.

The seed holds no generic item; every item parses as the kind of its folder; the
definitions pass W-12's cross-item checks; every label names a term the ontology modules
declare; nothing names the old core, which left the model without a bridge (ontology move,
phase 3); the historians' taxonomy is read only as a reference vocabulary; it ships no saved
run and no annotation set, and retires the annotation sets its history made, so the annotation
pool starts empty (decision 4A); the instance-data pool holds Daniel Motz's mockup vitae (F158).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final, cast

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
from dmw.content.project.item_contents import FewShotExampleContent, OntologyModuleContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.public.process import ANNOTATION_SET_SCHEMA, BINDINGS_SCHEMA, ArtifactContent
from dmw.content.public.project import read_item_file, stored_item_bytes
from dmw.content.term_alignment.upstream_modules import (
    UPSTREAM_MODULES_ROLE,
    UPSTREAM_MODULES_SCHEMA,
    UpstreamModules,
)
from dmw.kernel.ids import ItemId
from dmw.seeding import read_process_seed
from dmw.seeding.document_versions import file_with_loaded_documents
from dmw.seeding.process_seed import git_blob_id
from dmw.seeding.shipped_versions import SeedVersions
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.annual_reports_files import definitions_of, loaded_items
from tests.seed.seed_files import content_defaults

if TYPE_CHECKING:
    from dmw.kernel.refs import VersionRef
    from dmw.seeding import DmwApiClient, ProcessSeed
    from dmw.seeding.process_seed import SeedItem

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
RG_EXTENSION: Final = "RG extension"
"""RG's own modules are named so (the conventions, "Module boundaries and names"); every other
module is upstream and pinned."""
RG_EXTENSION_NAMESPACE: Final = "https://w3id.org/hisqu/rg-extension#"
DANIELS_REPOSITORY: Final = "https://github.com/HisQu/Ontology-Development"
DANIELS_COMMIT: Final = "c73ab7067b9c80aa1eb0851929c8f5c76606803b"
OWL_TIME_REPOSITORY: Final = "https://github.com/w3c/sdw-time"
OWL_TIME_COMMIT: Final = "dfe369f0e5e513a7809bc7b97a7b43f6b6c468f0"
"""Its `rdf/time.ttl` is the file http://www.w3.org/2006/time serves (versionIRI time#2016)."""


# The tests share one parse of the bundle, so they share one worker: its history alone is
# 2 MB of JSON. A test that changes a part copies it first.
pytestmark = pytest.mark.xdist_group("rg_seed")


@pytest.fixture(scope="module")
def seed() -> ProcessSeed:
    """The RG seed as the loader reads it."""
    return read_process_seed(SEED_DIRECTORY)


@pytest.fixture(scope="module")
def library() -> ProcessSeed:
    """The DMW library seed RG pins."""
    return read_process_seed(LIBRARY_DIRECTORY)


def upstream_modules(seed: ProcessSeed) -> list[SeedItem]:
    """The ontology modules RG takes from upstream: all but its own (RG_EXTENSION)."""
    return [
        item
        for item in seed.items
        if isinstance(item.file.content, OntologyModuleContent)
        and not item.file.content.name.startswith(RG_EXTENSION)
    ]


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
    its source digest and its item's digest. With W3C OWL-Time, in which FCX writes its date
    records without importing it (DMW follows no `owl:imports`, content D-8), pinned the same
    way, they are the whole upstream model; RG's own modules ("RG extension") are its own and
    pinned nowhere. The old core left without a bridge; its versions stay in the history
    (phase 3)."""
    artifacts = {
        str(item.file.item_id): item.file.content
        for item in seed.items
        if isinstance(item.file.content, ArtifactContent)
    }
    (bindings,) = (a for a in artifacts.values() if a.schema_name == BINDINGS_SCHEMA)
    pins = artifacts[bindings.content["roles"][UPSTREAM_MODULES_ROLE]]  # type: ignore[index, call-overload]
    modules = {str(item.file.item_id): item.path for item in upstream_modules(seed)}

    assert pins.schema_name == UPSTREAM_MODULES_SCHEMA
    pinned = UpstreamModules.model_validate(pins.content).modules
    assert sorted((str(pin.repository), pin.commit) for pin in pinned) == sorted(
        [(DANIELS_REPOSITORY, DANIELS_COMMIT)] * 6 + [(OWL_TIME_REPOSITORY, OWL_TIME_COMMIT)]
    )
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


@pytest.mark.parametrize("targeted", ["rg-core-repin", "rg-render-update"])
def test_the_targeted_seeds_move_the_model_and_the_rendering_each_alone(
    seed: ProcessSeed, targeted: str
) -> None:
    """Two targeted seeds bring a server's RG project to this seed, read from its own files,
    each item over a named version or new. `rg-core-repin`: every upstream module item and the
    pins artifact, so no module stays at an older pin (Johannes, 3 Nov 15:29). `rg-render-update`:
    the tool, step and Workflow "Render the regests", the regest review's fixes; the tool
    change waits for a second curator (R-2), so it is a load of its own and the repin never
    waits for it (Johannes, 3 Nov 17:47: split)."""
    (pins,) = (
        item
        for item in seed.items
        if isinstance(item.file.content, ArtifactContent)
        and item.file.content.schema_name == UPSTREAM_MODULES_SCHEMA
    )
    modules = upstream_modules(seed)
    rendering = [i for i in seed.items if i.path.stem in {"render-regests", "render-the-regests"}]
    moved = {"rg-core-repin": [*modules, pins], "rg-render-update": rendering}[targeted]

    assert sorted(item.kind.value for item in rendering) == ["step", "tool", "workflow"]
    (layer,) = read_process_seed(RG_DERIVED_ITEMS.parent / targeted).layers
    assert layer.replaces is not None
    assert {item.path.resolve(): item.content for item in layer.items} == {
        item.path.resolve(): item.content for item in moved
    }
    assert set(layer.replaces) == {str(item.file.item_id) for item in layer.items}


def test_rgs_model_declares_its_extension_namespace_and_a_seed_adds_it_alone(
    seed: ProcessSeed,
) -> None:
    """Johannes, 4 Nov 15:59: "Stop showing we can register later, we should not assume things
    that aren't there yet": a Run shows a bare address in a namespace the project's modules declare
    as plain text. RG's `rgx:` namespace, so far named only in its conventions, is declared by
    RG's own module, "RG extension": its prefix and its ontology with the preferred prefix and
    namespace. `rg-extension-namespace` adds that module to a server's RG project, and nothing
    else."""
    (own,) = (
        item
        for item in seed.items
        if isinstance(item.file.content, OntologyModuleContent)
        and item.file.content.name.startswith(RG_EXTENSION)
    )
    text = own.content.decode("utf-8")
    graph = pyoxigraph.Store()
    graph.load(own.content, format=pyoxigraph.RdfFormat.TURTLE)
    vann = "http://purl.org/vocab/vann/"
    ontology = pyoxigraph.NamedNode(RG_EXTENSION_NAMESPACE.rstrip("#"))
    preferred = {
        str(quad.predicate.value): str(quad.object.value)
        for quad in graph.quads_for_pattern(ontology, None, None)
        if str(quad.predicate.value).startswith(vann)
    }

    assert f"@prefix rgx: <{RG_EXTENSION_NAMESPACE}> ." in text
    assert preferred == {
        f"{vann}preferredNamespacePrefix": "rgx",
        f"{vann}preferredNamespaceUri": RG_EXTENSION_NAMESPACE,
    }
    (layer,) = read_process_seed(RG_DERIVED_ITEMS.parent / "rg-extension-namespace").layers
    assert [item.path.resolve() for item in layer.items] == [own.path.resolve()]
    assert layer.replaces == {str(own.file.item_id): None}


def test_the_view_profile_seed_moves_the_profile_alone(seed: ProcessSeed) -> None:
    """`view-profile` brings a deployed RG project's view profile to this seed's, over the
    version the server holds, and leaves its bindings: they bind the role `abox_view` to the
    profile by its ID, so a newer profile needs no new bindings (orchestrator, 4 Nov 15:33:
    replace only the profile, from live's version)."""
    (profile,) = (item for item in seed.items if item.path.name == "abox-view.json")
    (bindings,) = (
        item.file.content
        for item in seed.items
        if isinstance(item.file.content, ArtifactContent)
        and item.file.content.schema_name == BINDINGS_SCHEMA
    )
    assert bindings.content["roles"]["abox_view"] == str(profile.file.item_id)  # type: ignore[index, call-overload]

    (layer,) = read_process_seed(SEED_DIRECTORY / "view-profile").layers
    assert [item.path.resolve() for item in layer.items] == [profile.path.resolve()]
    assert layer.replaces is not None
    assert layer.replaces[str(profile.file.item_id)] is not None, "over the server's version"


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


def test_the_seed_ships_no_saved_run_and_retires_the_annotation_sets_its_history_made(
    seed: ProcessSeed,
) -> None:
    """Decision 4A (Johannes, 2 Nov; workflow-design-proposal.md 0.5): the recorded runs and
    the annotation sets leave the seed, so the annotation pool starts empty. The history still
    replays the change sets that made the sets, so the seed retires each one after its
    layers: a fresh load ends without them, and a load into a project that holds them
    removes them. Nothing else is retired."""
    made_by_history = {
        item.item_id: item.kind
        for history in seed.history
        for change_set in history.change_sets
        for items in (change_set.items, *(revision.items for revision in change_set.revisions))
        for item in items
        if item.operation == "create" and item.file and ANNOTATION_SET_SCHEMA in item.file
    }

    assert seed.saved_runs == ()
    assert not (SEED_DIRECTORY / "rg-derived" / "saved-runs").exists()
    assert not [item for item in seed.items if ANNOTATION_SET_SCHEMA.encode() in item.content], (
        "the annotation pool starts empty"
    )
    assert len(made_by_history) == 4
    assert {item.item_id: item.kind.value for item in seed.retired} == made_by_history


def test_a_load_knows_the_annotation_sets_it_wrote_on_its_documents_as_the_seeds(
    seed: ProcessSeed,
) -> None:
    """F158 part 2c (the orchestrator, 3 Nov 13:40): a project still holds the four annotation
    sets as an earlier load wrote them, on the loaded documents. The seed records each document
    they name (`document-records.json`, as the retired saved runs recorded it), so the next
    load maps them the same way, knows those versions as its own and retires them; without a
    record it keeps them as a person's (shipped_versions.py)."""
    recorded = {document.version for document in seed.recorded_documents}
    made = [
        item.file.encode()
        for history in seed.history
        for change_set in history.change_sets
        for items in (change_set.items, *(revision.items for revision in change_set.revisions))
        for item in items
        if item.file and ANNOTATION_SET_SCHEMA in item.file
    ]
    loaded = {version: f"{ItemId.generate()}@{'b' * 40}" for version in recorded}
    own = SeedVersions(made).including(file_with_loaded_documents(f, loaded) for f in made)
    retired = {item.item_id for item in seed.retired}

    on_loaded_documents = {
        str(read_item_file(mapped).item_id): git_blob_id(stored_item_bytes(mapped))
        for mapped in (file_with_loaded_documents(file, loaded) for file in made)
        if mapped not in made
    }

    assert set(on_loaded_documents) == retired, "each retired set names a recorded document"
    no_api = cast("DmwApiClient", _NoApi())
    assert all(own.wrote(no_api, f"{id_}@{blob}") for id_, blob in on_loaded_documents.items())


class _NoApi:
    """A load's API that no question about a stored blob of the seed's reaches."""

    def item_file(self, reference: str) -> bytes:
        message = f"read {reference}"
        raise AssertionError(message)


def test_the_seed_retires_every_recording_it_shipped_as_a_saved_run(seed: ProcessSeed) -> None:
    """Decision 4A, option 2 (2 Nov): the Runs servers imported from the seed's recordings
    leave at its next load, unless people built on them. The seed names each recording it
    ever shipped in `rg-derived/saved-runs/`, by its provenance: the six of 0.5 and three that
    left it earlier (20 and 28 Oct). No two are the same recording."""
    retired = [(run.recorded_at, run.model, run.connector_version) for run in seed.retired_runs]

    assert len(retired) == len(set(retired)) == 9
    assert all(recorded_at.tzinfo is not None for recorded_at, _model, _version in retired)


def test_the_document_records_are_of_the_corpus_commit_the_seed_pins() -> None:
    """F158 (the orchestrator, 3 Nov): the examples' document records hold the texts' digests
    as the converter makes them from the RG_data commit corpus/source.json pins, so a load maps
    the sources; a repin without `seed/rg/document_records.py` would leave every one unmapped."""
    pinned = json.loads((SEED_DIRECTORY / "corpus" / "source.json").read_bytes())["commit"]
    records = json.loads((SEED_DIRECTORY / "document-records.json").read_bytes())

    assert records["source_commit"] == pinned


def test_the_instance_data_pool_holds_daniels_mockup_vitae_each_on_its_rg_document(
    seed: ProcessSeed,
) -> None:
    """F158 (Johannes, 3 Nov): Daniel Motz's mockup vitae are RG's few-shot examples for
    instance data (pool `abox`). Each is an ordinary example and names its RG document as its
    source through a document record, so a load names the loaded document: example ranking
    reads that document's corpus vectors, and a Run on it leaves the example out (V-7)."""
    recorded = {document.version: document.key for document in seed.recorded_documents}
    examples = [
        item.file.content
        for item in seed.items
        if isinstance(item.file.content, FewShotExampleContent) and "abox" in item.file.content.tags
    ]

    assert {recorded.get(str(example.source)) for example in examples} == {
        "10301482",  # rgi_RG_III_01482.ttl
        "10602029",  # rgi_RG_VI_02029.ttl
        "10900109",  # rgi_instances.ttl, scenarios S1 to S6
        "10406680",  # rgi_instances.ttl, scenario S9
    }
    assert len(examples) == 4
    assert all(example.expected_violations is None for example in examples)


def test_rg_writes_its_entry_keys_short_as_volume_and_entry() -> None:
    """Johannes, 29 Oct: "switch seemless between 10300058 and 3/58", as v1 did: RG's corpus
    configuration declares the short form, so no code knows RG's spelling (FR-CORPUS-1)."""
    configuration = SegmentationConfiguration.model_validate(
        json.loads((SEED_DIRECTORY / "corpus" / "segmentation.json").read_text(encoding="utf-8"))
    )
    assert keys_written("3/58", configuration.key_forms) == ("3/58", "10300058")
    assert keys_written("10/1", configuration.key_forms) == ("10/1", "11000001")


def test_rgs_conventions_name_the_mappings_term_alignment_accepts() -> None:
    """F165 (Johannes, 4 Nov 15:57: "Yes i take that recommendation and get it in the 21:00
    version"): RG's conventions for new terms say what AL-3 accepts. A new term that shares a
    reference concept's register form maps to it with one of the SKOS matches AL-3 counts, never
    with `skos:relatedMatch`; in the RG III 57 Run an agent's relatedMatch was refused."""
    shapes = (LIBRARY_DIRECTORY / "items" / "shapes" / "dmw-term-alignment-shapes.ttl").read_text(
        encoding="utf-8"
    )
    al3 = shapes[shapes.index("dmwas:AL-3 ") : shapes.index("dmwas:AL-4 ")]
    accepted = set(re.findall(r"skos:(\w+Match)", al3))
    conventions = (ITEMS / "artifacts" / "modelling-conventions.md").read_text(encoding="utf-8")
    start = conventions.index("## New terms")
    new_terms = conventions[start : conventions.index("\n## ", start)]

    assert accepted, "AL-3 names the mappings it accepts"
    for mapping in accepted:
        assert f"`skos:{mapping}`" in new_terms, mapping
    for named in set(re.findall(r"skos:(\w+Match)", new_terms)) - accepted:
        assert f"never `skos:{named}`" in new_terms, named
    assert "never `skos:relatedMatch`" in new_terms
