"""Load a seed into a project, as a curator would (processes-build-plan.md WP8b, build plan
M2-B4): the corpus first, if the seed has one, then each layer of items as one change set,
merged after its checks: `items/`, then `prepared/` if asked for.

Every step looks before it writes, so running it again only adds what is missing. The
`items/` layer leaves an existing item as it is, even if the team has changed it since (the
guideline, for example, is rebuilt by a Workflow). A library seed replays its history
first, and its `items/` then replace the definitions the history left; a project seed pins
its libraries after its items (process-governance.md PG-5). The `prepared/` layer is what the demo
makes live: it gives a definition the project holds at another version the prepared
version, as a new version of the same item, so steps that name the item read it at once.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.public.corpus import CORPUS_CURATION_KIND
from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, ModuleKind, ProjectBindings
from dmw.content.public.project import read_item_file
from dmw.seeding.api_client import DMW_LIBRARY_NAME
from dmw.seeding.corpus_loading import CorpusSeedReport, import_corpus, record_seed_source
from dmw.seeding.document_versions import file_with_loaded_documents, loaded_seed
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.hosted_sources import HostedSourceReport, seed_hosted_sources
from dmw.seeding.item_replacement import bindings_keeping_pins, replaces, written_reference
from dmw.seeding.library_pins import ProjectPins
from dmw.seeding.loader_change_sets import (
    change_set_title,
    merge_loader_change_set,
    pin_title,
)
from dmw.seeding.process_seed import ExistingItemPolicy, SeedLayer, read_process_seed
from dmw.seeding.project_curators import curate_seeded_kinds
from dmw.seeding.retired_items import retired_item_removals
from dmw.seeding.retired_runs import RunsRetiredReport, retire_runs
from dmw.seeding.saved_run_seeding import SavedRunReport, replay_history, seed_saved_runs
from dmw.seeding.shipped_versions import SeedVersions, layer_versions, seed_versions
from dmw.seeding.targeted_seed import require_replaced_version, require_replaced_versions

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from pydantic import JsonValue

    from dmw.seeding.api_client import ChangeSetHead, DmwApiClient, SignedInUser
    from dmw.seeding.process_seed import ProcessSeed, SeedItem

_OPEN_STATE: Final = "open"
CORE_LAYER: Final = "DMW process ontology"


@dataclass(frozen=True, slots=True)
class LayerReport:
    name: str
    items_added: int
    items_replaced: int
    """Definitions the project held at another version, given the layer's version."""
    items_present: int
    """Items left as they are: already at this version, or kept by the layer's policy."""
    merged_change_set_ids: tuple[str, ...]
    items_kept_changed: tuple[str, ...] = ()
    """Of those, items changed on the server since the seed: kept, never overwritten."""
    items_retired: int = 0
    """Items the seed retired, removed in this layer's change set."""


@dataclass(frozen=True, slots=True)
class SeedReport:
    project_id: str
    project_created: bool
    curated_kinds_added: tuple[str, ...]
    """Item kinds the user was made curator of, so they could merge the seed."""
    corpus: CorpusSeedReport | None
    """`None` for a seed without a corpus."""
    layers: tuple[LayerReport, ...]
    saved_runs: tuple[SavedRunReport, ...] = ()
    """The example Threads imported after the items, in order."""
    history: tuple[SavedRunReport, ...] = ()
    """The change set histories replayed before the items."""
    library_pins: tuple[str, ...] = ()
    """The library versions the bindings pin, as `<name> at <content version>`."""
    started_at: str | None = None
    """The content version the project started at; `None` for the installation's load."""
    hosted_sources: tuple[HostedSourceReport, ...] = ()
    """The hosted sources the seed carries, and what loading did with each."""
    runs_retired: RunsRetiredReport | None = None
    """What the project did with the Runs imported from recordings the seed retired; `None`
    when it retired none."""
    retired_kept_changed: tuple[str, ...] = ()
    """Items the seed retired that a person changed on the server since: kept, not removed."""

    @property
    def items_added(self) -> int:
        return sum(layer.items_added for layer in self.layers)

    @property
    def items_present(self) -> int:
        return sum(layer.items_present for layer in self.layers)

    @property
    def merged_change_set_ids(self) -> tuple[str, ...]:
        return tuple(
            change_set_id for layer in self.layers for change_set_id in layer.merged_change_set_ids
        )


@dataclass(slots=True)
class _LayerEdits:
    edits: list[JsonValue]
    written: list[SeedItem]
    """Items the change set creates or replaces, whose bytes must land as written."""
    added: int
    replaced: int
    kept_changed: list[str] = field(default_factory=list)
    """Items the project holds at a version the seed never shipped, kept as they are."""


def seed_libraries(
    api: DmwApiClient, seed: ProcessSeed, *, user: SignedInUser
) -> tuple[SeedReport, ...]:
    """Load each library the seed pins from its own seed folder, under its project name,
    before the seed itself (PG-5). The DMW library is the server's to load."""
    reports: list[SeedReport] = []
    for library_seed in seed.libraries:
        if library_seed.seed is None:
            continue
        if seed.directory is None:
            message = f"The seed {seed.name} names libraries but no folder to find them from."
            raise SeedingFailedError(message)
        library = read_process_seed(seed.directory / library_seed.seed)
        reports.append(seed_processes(api, library, project_name=library_seed.project, user=user))
    return tuple(reports)


def seed_processes(  # noqa: PLR0913 - the seed, where to load it, as whom, through which origin
    api: DmwApiClient,
    seed: ProcessSeed,
    *,
    project_name: str,
    user: SignedInUser,
    project_id: str | None = None,
    origin: str | None = None,
    move_corpus_source: bool = False,
    installation: bool = False,
) -> SeedReport:
    """Seed the project named `project_name`, creating it if `user` sees none by that name;
    or the project `project_id`. `installation`: the server loads the DMW library into its own
    project and replaces what it finds; every other load keeps a person's versions.
    `origin` is the server's, for the Git pushes of the hosted sources the seed carries.
    An existing corpus takes documents of another source commit than it records only with
    `move_corpus_source` (corpus_loading.py). `SeedingFailedError` if a step fails; what was
    done before stays (and is skipped on the next run)."""
    loads_by_name = project_id is None
    if loads_by_name and any(library.project == DMW_LIBRARY_NAME for library in seed.libraries):
        api.wait_for_dmw_library()  # its items and pins build on the version this start ships
    project_id, project_created = (
        (project_id, False) if project_id is not None else _project(api, project_name)
    )
    targeted = any(layer.replaces is not None for layer in seed.layers)
    # A load keeps what people changed on the server since the seed (F158 part 2c), in every
    # writer but the core, which must match this server (M-4). Only the installation's own
    # library load (`installation`) replaces as before; a project chosen by ID keeps too.
    own = None if installation and not targeted else seed_versions(seed)
    if own is not None:
        require_replaced_versions(api, project_id, seed, own)  # a targeted seed, before writes
    curated_kinds_added = _make_curator(api, project_id, user, seed)
    corpus = (
        None
        if seed.corpus is None
        else import_corpus(api, project_id, seed.corpus, move_source=move_corpus_source)
    )
    seed, loaded = loaded_seed(api, seed, None if corpus is None else corpus.corpus_version)
    if own is not None:  # every version as the load maps it, earlier ones too (Sol r4 S9)
        versions = {} if loaded is None else loaded.by_recorded_version
        own = own.including(file_with_loaded_documents(file, versions) for file in own.files)
    core = _update_core(api, project_id, seed)
    _declare_library(api, project_id, seed)
    pins = _project_pins(seed, own)
    retired = frozenset(item.item_id for item in seed.retired)
    history = tuple(
        replay_history(api, project_id, past, pins, retired=retired, own=own)
        for past in seed.history
    )
    # The items the seed retired go in its first layer's change set, so that layer's checks
    # read the head the load leaves, without them (PS-2 on a retired root, 3 Nov). They are read
    # once that layer's pending change sets are merged: a load stopped after its proposal has
    # removed them by then (Sol r1 S1). One a person changed on the server since is kept (2c).
    curated_by_retiring: list[str] = []
    retired_kept: list[str] = []

    def retirements() -> list[JsonValue]:
        removals, removed_kinds, kept = retired_item_removals(api, project_id, seed, own)
        retired_kept.extend(kept)
        if removals:
            curated_by_retiring.extend(curate_seeded_kinds(api, project_id, user, removed_kinds))
        return removals

    layers = (
        *(() if core is None else (core,)),
        *(
            _seed_layer(
                api,
                project_id,
                seed.name,
                layer,
                own=own,
                retirements=retirements if index == 0 else None,
            )
            for index, layer in enumerate(seed.layers)
        ),
    )
    curated_kinds_added += tuple(curated_by_retiring)
    runs_retired = retire_runs(api, project_id, seed.retired_runs)
    hosted_sources = _hosted_sources(api, project_id, seed, origin)
    library_pins = pin_libraries(api, project_id, seed)
    if corpus is not None and seed.corpus is not None:
        corpus = record_seed_source(api, corpus, seed.corpus)
    saved_runs = seed_saved_runs(api, project_id, seed.saved_runs, pins, loaded)
    if pins is not None and seed.saved_runs:
        library_pins = pin_libraries(api, project_id, seed)  # the runs' replays pinned older
    # The project starts once loaded, its versions at 1.0.0 (I-7); the installation starts
    # its own project.
    started_at = api.start_project(project_id) if loads_by_name else None
    return SeedReport(
        project_id=project_id,
        project_created=project_created,
        curated_kinds_added=curated_kinds_added,
        corpus=corpus,
        layers=layers,
        saved_runs=saved_runs,
        history=history,
        library_pins=library_pins,
        started_at=started_at,
        hosted_sources=hosted_sources,
        runs_retired=runs_retired,
        retired_kept_changed=tuple(retired_kept),
    )


def _hosted_sources(
    api: DmwApiClient, project_id: str, seed: ProcessSeed, origin: str | None
) -> tuple[HostedSourceReport, ...]:
    if not seed.hosted_sources:
        return ()
    if origin is None or seed.directory is None:
        message = f"The seed {seed.name} carries hosted sources; load it with the server's origin."
        raise SeedingFailedError(message)
    return seed_hosted_sources(
        api, project_id, seed.hosted_sources, seed_directory=seed.directory, origin=origin
    )


def _seed_layer(  # noqa: PLR0913 - where, which layer, and what the load keeps and removes
    api: DmwApiClient,
    project_id: str,
    seed_name: str,
    layer: SeedLayer,
    *,
    own: SeedVersions | None = None,
    retirements: Callable[[], Sequence[JsonValue]] | None = None,
) -> LayerReport:
    """The layer as one merged change set, with the removals `retirements` reads (the items
    the seed retired) in it, so its checks read the head the load leaves. They are read after
    the layer's open change sets are merged, so a stopped load's proposal removes them once."""
    title = change_set_title(seed_name, layer.name)
    reason = f"The seed {seed_name}/{layer.name}, loaded by dmw-seed-processes."
    merged = [
        merge_loader_change_set(api, change_set.change_set_id, reason)
        for change_set in api.change_sets(project_id, state=_OPEN_STATE)
        if change_set.title == title
    ]
    planned = _layer_edits(api, project_id, layer, own)
    kept = tuple(planned.kept_changed)
    removals = () if retirements is None else retirements()
    edits = [*planned.edits, *removals]
    # An RDF item is compared as written, but stored canonically: edits the server finds
    # change nothing open no change set, and the layer is unchanged.
    proposed = (
        api.propose_unless_unchanged(project_id, title, edits, client_key=None, exact_items=True)
        if edits
        else None
    )
    if proposed is None:
        return LayerReport(
            name=layer.name,
            items_added=0,
            items_replaced=0,
            items_present=len(layer.items),
            merged_change_set_ids=tuple(merged),
            items_kept_changed=kept,
        )
    _require_stored_as_written(proposed, planned.written, seed_name)
    merged.append(merge_loader_change_set(api, proposed.change_set.change_set_id, reason))
    return LayerReport(
        name=layer.name,
        items_added=planned.added,
        items_replaced=planned.replaced,
        items_present=len(layer.items) - planned.added - planned.replaced,
        merged_change_set_ids=tuple(merged),
        items_kept_changed=kept,
        items_retired=len(removals),
    )


def _layer_edits(
    api: DmwApiClient, project_id: str, layer: SeedLayer, own: SeedVersions | None = None
) -> _LayerEdits:
    """The layer's edits. With `own`, an item the project holds at a version the seed did
    not write is kept: a person changed it on the server since (F158 part 2c). The bindings'
    merge keeps the project's pins, the loader's own writes."""
    planned = _LayerEdits(edits=[], written=[], added=0, replaced=0)
    for item in layer.items:
        reference = api.item_reference(project_id, str(item.file.item_id))
        # the edit's base, as checked
        require_replaced_version(api, layer, item, reference, own or layer_versions(layer))
        if reference is None:
            planned.edits.append(_edit(item, "create"))
            planned.written.append(item)
            planned.added += 1
        elif replaces(api, layer.existing_items, reference, item):
            based_on = reference.split("@", 1)[1]
            if own is not None and not own.wrote(api, reference):
                planned.kept_changed.append(f"{item.path.name} ({item.file.item_id})")
                continue
            bindings = bindings_keeping_pins(api, reference, item)
            if bindings is None:
                planned.edits.append(_edit(item, "replace", based_on=based_on))
                planned.written.append(item)
                planned.replaced += 1
            elif bindings.wanted != bindings.stored:
                edit = _edit(item, "replace", based_on=based_on, content=bindings.wanted)
                planned.edits.append(edit)
                planned.replaced += 1
    return planned


def _project(api: DmwApiClient, name: str) -> tuple[str, bool]:
    matching = [project for project in api.projects() if project.name == name]
    if len(matching) > 1:
        message = f"You see {len(matching)} projects named {name!r}; rename all but one."
        raise SeedingFailedError(message)
    if matching:
        return matching[0].id, False
    return api.create_project(name).id, True


def _make_curator(
    api: DmwApiClient, project_id: str, user: SignedInUser, seed: ProcessSeed
) -> tuple[str, ...]:
    """Make `user` curator of every item kind the seed has, its `prepared/` layer included,
    where they are not yet: the merge needs an approval of every item (reviews.md R-2), and
    a demo on the starter merges live what `prepared/` holds. With a corpus, also of the
    project's corpora, whose proposed imports a curator merges (Q-30)."""
    seeded = {kind.value for kind in seed.curated_kinds}
    if seed.corpus is not None:
        seeded.add(CORPUS_CURATION_KIND)
    return curate_seeded_kinds(api, project_id, user, seeded)


def _edit(
    item: SeedItem,
    operation: str,
    *,
    based_on: str | None = None,
    content: ArtifactContent | None = None,
) -> JsonValue:
    """The edit writing `item`, as its seed file holds it unless `content` is given."""
    stored = item.file.content if content is None else content
    written: JsonValue = stored.model_dump(mode="json")
    edit: dict[str, JsonValue] = {
        "operation": operation,
        "item_id": str(item.file.item_id),
        "content": written,
    }
    if based_on is not None:
        edit["based_on"] = based_on
    return edit


def _require_stored_as_written(
    proposed: ChangeSetHead, items: list[SeedItem], seed_name: str
) -> None:
    """Definitions must land byte for byte, or the versions other definitions pin would not
    resolve. The change set stays open for a curator to scrap."""
    stored = {change.item_id: change.new for change in proposed.items}
    changed = [
        item.path.name
        for item in items
        if item.stored_as_written and stored.get(str(item.file.item_id)) != written_reference(item)
    ]
    if changed:
        message = (
            f"These seed files are not in their canonical form: {', '.join(changed)}. "
            f"Run `uv run python seed/{seed_name}/repin.py` and seed again; scrap change set "
            f"{proposed.change_set.change_set_id} in Reviews."
        )
        raise SeedingFailedError(message)


def _project_pins(seed: ProcessSeed, own: SeedVersions | None = None) -> ProjectPins | None:
    """Where a project seed that pins libraries restores their recorded states (PG-5)."""
    item = seed_bindings(seed)
    if not seed.libraries or item is None or not isinstance(item.file.content, ArtifactContent):
        return None
    return ProjectPins(
        seed_name=seed.name,
        item_id=str(item.file.item_id),
        bindings=item.file.content,
        made=None if own is None else own.made,
    )


def seed_bindings(seed: ProcessSeed) -> SeedItem | None:
    """The seed's bindings artifact (PG-5), if it has one."""
    return next(
        (
            item
            for item in seed.items
            if isinstance(item.file.content, ArtifactContent)
            and item.file.content.schema_name == BINDINGS_SCHEMA
        ),
        None,
    )


def _update_core(api: DmwApiClient, project_id: str, seed: ProcessSeed) -> LayerReport | None:
    """The core the project holds brought to the seed's release, before any change set: each
    one's checks refuse a core older than this server (M-4). One it lacks comes with the
    items, as before; `None` then."""
    held = tuple(i for i in seed.core if api.item_reference(project_id, str(i.file.item_id)))
    layer = SeedLayer(CORE_LAYER, held, ExistingItemPolicy.REPLACE_CHANGED)
    return _seed_layer(api, project_id, seed.name, layer) if held else None


def _declare_library(api: DmwApiClient, project_id: str, seed: ProcessSeed) -> None:
    """A library's bindings first, with the starters they name, as their own merged change
    set, so its history and items are checked as a library's: their floating item IDs name
    project data (PG-5)."""
    item = seed_bindings(seed)
    if item is None or not isinstance(item.file.content, ArtifactContent):
        return
    bindings = ProjectBindings.model_validate(item.file.content.content)
    if bindings.module is not ModuleKind.LIBRARY:
        return
    if api.item_reference(project_id, str(item.file.item_id)) is not None:
        return
    starter_ids = set(bindings.starters.values())
    declared = [item, *(other for other in seed.items if str(other.file.item_id) in starter_ids)]
    title = change_set_title(seed.name, "module")
    proposed = api.propose_change_set(
        project_id,
        title,
        [_edit(declared_item, "create") for declared_item in declared],
        exact_items=True,
    )
    _require_stored_as_written(proposed, declared, seed.name)
    merge_loader_change_set(
        api, proposed.change_set.change_set_id, f"{title}: declare the library first."
    )


def pin_libraries(api: DmwApiClient, project_id: str, seed: ProcessSeed) -> tuple[str, ...]:
    """Pin each library the seed names at its latest content version in the project's
    bindings artifact, as one merged change set, a library bump on later runs (PG-5).
    `SeedingFailedError` if the seed has no bindings or a library is not loaded yet."""
    if not seed.libraries:
        return ()
    bindings_item = seed_bindings(seed)
    if bindings_item is None:
        message = f"The seed {seed.name} names libraries but has no {BINDINGS_SCHEMA} artifact."
        raise SeedingFailedError(message)
    item_id = str(bindings_item.file.item_id)
    reference = api.item_reference(project_id, item_id)
    target = _project_pins(seed)
    if reference is None or target is None:
        message = f"The project lacks the seed's bindings artifact {item_id}."
        raise SeedingFailedError(message)
    current = read_item_file(api.item_file(reference)).content
    assert isinstance(current, ArtifactContent)  # noqa: S101 - the seed's own item, by ID
    libraries = dict(ProjectBindings.model_validate(current.content).libraries)
    pins: list[str] = []
    for library_seed in seed.libraries:
        library = api.library_named(library_seed.project)
        latest = api.project_content(library.id).latest_version
        libraries[library.id] = latest
        pins.append(f"{library_seed.project} at {latest}")
    names = [library_seed.project for library_seed in seed.libraries]
    target.write(api, project_id, libraries, title=pin_title(seed.name, names, as_recorded=False))
    return tuple(pins)
