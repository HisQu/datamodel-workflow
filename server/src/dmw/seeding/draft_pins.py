"""The pins of a seed's drafts, completed where the seed loads them (the pins are
`upstream_modules.py`'s; built provisionally 2026-12-09, awaiting Johannes: the
orchestrator's decision that the pin owns the project's draft, ontology-self-pin).

A seed may load a released ontology as its project's draft (`released_modules`, graph
`model`) and pin that draft to the repository file it ships from, so the draft follows the
file and a change merged in the project goes back to it. The seed's files cannot say what
the draft holds on a server: the shipped file changes with DMW, and an installation seeded
earlier holds an older one. So the seed's pins name the last release's commit and file and
no `item_sha256`, and the load records the draft as the project holds it: the base an
import compares with (`lost_local_edits`), so the first import brings the draft to the
branch. It records only a draft whose version the loader made, so an edit made in DMW is
never taken for that base; such a draft keeps no hash, and the import names it.

The loop's invariant, that a pinned item is its pinned commit's file as imported (the pin's
`item_sha256`), does not hold for such a draft until that first import: on a development
build the draft is newer than the release its pin names. Module B refuses to propose a change
upstream while it does not hold (`UpstreamProposals`, rule `module_not_imported`), so no pull
request is cut from the wrong file.

An installation seeded before the pins gets them by loading the seed again: the pins
artifact is a new item, and the project's bindings bind it unless they bind other pins. They
bind it in the `items/` layer's own change set (`pins_binding`), so the modules the pins make
held (package held-imports: an import from another repository is reasoned on, never checked)
are held in the very version that adds them.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, ProjectBindings
from dmw.content.public.project import CheckedGraph, read_item_file
from dmw.content.public.reviews import (
    UPSTREAM_MODULES_ROLE,
    UPSTREAM_MODULES_SCHEMA,
    UpstreamModules,
)
from dmw.kernel.refs import VersionRef
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.loader_change_sets import (
    change_set_title,
    made_by_loader,
    merge_loader_change_set,
)
from dmw.seeding.process_seed import read_seed_manifest

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue

    from dmw.content.public.reviews import UpstreamModule
    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import ProcessSeed, SeedItem

PINS_LAYER: Final = "pin the drafts"


@dataclass(frozen=True, slots=True)
class DraftPins:
    recorded: tuple[str, ...]
    """The drafts, by item ID, whose pin now names the draft's hash."""
    edited: tuple[str, ...]
    """The drafts a person changed since the seed loaded them: their pins name no hash."""
    bound: bool
    """Whether this load bound the pins in the project's bindings."""
    change_set_id: str | None


def pin_drafts(api: DmwApiClient, project_id: str, seed: ProcessSeed) -> DraftPins | None:
    """Complete the seed's pins of its drafts in the project, after its `items/` layer, as one
    merged loader change set: each pin of a draft without `item_sha256` names the draft's
    stored file's, and the bindings bind the pins if they bind none. `None` for a seed without
    pins or drafts; nothing changes on a later load."""
    seeded = _seed_artifact(seed, UPSTREAM_MODULES_SCHEMA)
    drafts = _released_drafts(seed)
    if seeded is None or not drafts:
        return None
    title = change_set_title(seed.name, PINS_LAYER)
    reason = f"{title}, by dmw-seed-processes."
    for open_change_set in api.change_sets(project_id, state="open"):
        if open_change_set.title == title:  # a stopped load's proposal
            merge_loader_change_set(api, open_change_set.change_set_id, reason)
    pins_id = str(seeded.file.item_id)
    pins_ref = _held(api, project_id, pins_id)
    pins_artifact = _artifact(api, pins_ref)
    pins = UpstreamModules.model_validate(pins_artifact.content)
    candidate_drafts = frozenset(pin.module for pin in pins.modules) & drafts
    by_loader = made_by_loader(api, project_id) if candidate_drafts else None
    recorded: list[str] = []
    edited: list[str] = []
    modules = [
        _updated_pin(
            api,
            project_id,
            pins_id,
            pin,
            candidate_drafts=candidate_drafts,
            by_loader=by_loader,
            recorded=recorded,
            edited=edited,
        )
        for pin in pins.modules
    ]
    edits: list[JsonValue] = []
    if recorded:
        completed = pins.model_copy(update={"modules": tuple(modules)})
        content = completed.model_dump(mode="json", exclude_none=True)
        edits.append(_replace(pins_artifact.model_copy(update={"content": content}), pins_ref))
    bindings_edit = _bound_pins(api, project_id, seed, pins_id)
    if bindings_edit is not None:
        edits.append(bindings_edit)
    change_set_id = None
    if edits:
        proposed = api.propose_change_set(project_id, title, edits, exact_items=True)
        change_set_id = merge_loader_change_set(api, proposed.change_set.change_set_id, reason)
    return DraftPins(
        recorded=tuple(recorded),
        edited=tuple(edited),
        bound=bindings_edit is not None,
        change_set_id=change_set_id,
    )


def _updated_pin(  # noqa: PLR0913 - one pin's refresh decision
    api: DmwApiClient,
    project_id: str,
    pins_id: str,
    pin: UpstreamModule,
    *,
    candidate_drafts: frozenset[str],
    by_loader: Callable[[str], bool] | None,
    recorded: list[str],
    edited: list[str],
) -> UpstreamModule:
    draft = api.item_reference(project_id, pin.module) if pin.module in candidate_drafts else None
    if draft is None or by_loader is None:
        return pin
    if pin.item_sha256 is None:
        if not by_loader(pin.module):
            edited.append(pin.module)
            return pin
        stored = hashlib.sha256(api.item_file(draft)).hexdigest()
        recorded.append(pin.module)
        return pin.model_copy(update={"item_sha256": stored})
    stored = hashlib.sha256(api.item_file(draft)).hexdigest()
    if stored != pin.item_sha256 and by_loader(pin.module) and by_loader(pins_id):
        recorded.append(pin.module)
        return pin.model_copy(update={"item_sha256": stored})
    return pin


def pins_binding(
    api: DmwApiClient,
    project_id: str,
    seed: ProcessSeed,
    *,
    planned_item_ids: frozenset[str] = frozenset(),
) -> tuple[JsonValue, ...]:
    """For the seed's `items/` layer, the edit `pin_drafts` would make binding the seed's pins,
    earlier: in a project that already holds the seed's bindings and binds no pins. None for a
    seed without pins, drafts or bindings, a project the layer writes the bindings in, or
    bindings that bind pins."""
    pins = _seed_artifact(seed, UPSTREAM_MODULES_SCHEMA)
    bindings = _seed_artifact(seed, BINDINGS_SCHEMA)
    if (
        pins is None
        or bindings is None
        or str(bindings.file.item_id) in planned_item_ids
        or not _released_drafts(seed)
        or api.item_reference(project_id, str(bindings.file.item_id)) is None
    ):
        return ()
    bound = _bound_pins(api, project_id, seed, str(pins.file.item_id))
    return () if bound is None else (bound,)


def _bound_pins(
    api: DmwApiClient, project_id: str, seed: ProcessSeed, pins_id: str
) -> JsonValue | None:
    """The bindings with the pins bound, if they bind no pins yet; `None` otherwise."""
    seeded = _seed_artifact(seed, BINDINGS_SCHEMA)
    if seeded is None:
        return None
    reference = _held(api, project_id, str(seeded.file.item_id))
    artifact = _artifact(api, reference)
    bindings = ProjectBindings.model_validate(artifact.content)
    if UPSTREAM_MODULES_ROLE in bindings.roles:
        return None
    roles = {**bindings.roles, UPSTREAM_MODULES_ROLE: pins_id}
    content = bindings.model_copy(update={"roles": roles}).model_dump(mode="json")
    return _replace(artifact.model_copy(update={"content": content}), reference)


def _released_drafts(seed: ProcessSeed) -> frozenset[str]:
    """The item IDs of the released modules the seed loads as drafts (graph `model`)."""
    if seed.directory is None:
        return frozenset()
    released = read_seed_manifest(seed.directory).released_modules
    return frozenset(m.item_id for m in released if m.graph is CheckedGraph.MODEL)


def _seed_artifact(seed: ProcessSeed, schema: str) -> SeedItem | None:
    return next(
        (
            item
            for item in seed.items
            if isinstance(item.file.content, ArtifactContent)
            and item.file.content.schema_name == schema
        ),
        None,
    )


def _held(api: DmwApiClient, project_id: str, item_id: str) -> str:
    reference = api.item_reference(project_id, item_id)
    if reference is None:
        message = f"The project lacks the seed's item {item_id} after its items layer."
        raise SeedingFailedError(message)
    return reference


def _artifact(api: DmwApiClient, reference: str) -> ArtifactContent:
    content = read_item_file(api.item_file(reference)).content
    if not isinstance(content, ArtifactContent):
        message = f"Item {reference} is no artifact."
        raise SeedingFailedError(message)
    return content


def _replace(content: ArtifactContent, reference: str) -> JsonValue:
    parsed = VersionRef.parse(reference)
    return {
        "operation": "replace",
        "item_id": str(parsed.item_id),
        "content": content.model_dump(mode="json", by_alias=True),
        "based_on": str(parsed.version),
    }
