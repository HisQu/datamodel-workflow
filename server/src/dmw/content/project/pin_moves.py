"""Moving pins through a project's items (#282): the one cascade that gives every item pinning a
replaced version the new one, until nothing changes. Pure but for the fingerprint it is given.

A move maps an exact version (`<item id>@<blob>`) to the one that takes its place. An item
whose pins move gets a new version, whose fingerprint is a move of its own, so the cascade runs
step → Workflow → Workflow until no fingerprint changes. Pins name exact blobs, so it settles
unless items pin each other's versions in a cycle (A at one version pins B, B at another pins
that A), which is refused with a plain reason. What moves is what a run executes
(`ReferencePurpose.RUN`) and a bindings artifact's library versions; prose, code, an
artifact's own content and the lineage an item records (`derived_from`, `kind_of`: the exact
versions it comes from, FR-WF-7) stay.

The DMW process ontology's upgrade moves the pins of the items it rewrote this way; "Move
dependents" moves those of the items that pin older versions of what a change set changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import project_bindings_of
from dmw.content.process.definition_references import (
    ReferencePurpose,
    repinned,
    structured_references,
)
from dmw.content.project.item_contents import OntologyModuleContent, ShapesContent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class HeldVersion:
    """An item as the cascade starts from it: the version it is stored at, and its content
    before pins move (an upgrade's rewrite, or the stored content)."""

    blob: GitObjectId
    content: AnyItemContent


@dataclass(frozen=True, slots=True)
class MovedVersion:
    """An item's content with its pins moved, and that content's fingerprint."""

    content: AnyItemContent
    blob: GitObjectId


def repin_to_fixpoint(
    items: Mapping[ItemId, HeldVersion],
    pins: dict[str, str],
    fingerprint: Callable[[ItemId, AnyItemContent], GitObjectId],
    *,
    types: TypeModel,
) -> dict[ItemId, MovedVersion]:
    """Each of `items` with every pin in `pins` moved, again until no fingerprint changes;
    `pins` gains each item's own move where its fingerprint differs from its stored one."""
    moved: dict[ItemId, MovedVersion] = {}
    for _round in range(len(items) + 1):
        changed = False
        for item_id, held in items.items():
            final = with_pins(held.content, pins, types)
            current = moved.get(item_id)
            if current is None or final != current.content:
                current = MovedVersion(final, fingerprint(item_id, final))
                moved[item_id] = current
            if current.blob != held.blob:
                own = f"{item_id}@{held.blob}"
                successor = f"{item_id}@{current.blob}"
                earlier = pins.get(own)
                if earlier != successor:
                    # A move that ended on the held version, or on its earlier successor, ends
                    # on this one now, so no dependent keeps a version the move passed through.
                    for source, target in list(pins.items()):
                        if target in (own, earlier):
                            pins[source] = successor
                    pins[own] = successor
                    changed = True
        if not changed:
            return moved
    message = (
        "These items pin each other's versions in a cycle, so their pins cannot be moved "
        "together; move one of those pins by hand first."
    )
    raise DmwError(
        ErrorCode.INVALID_VALUE, message, details={"items": ", ".join(sorted(map(str, items)))}
    )


def moved_dependents(
    items: Mapping[ItemId, HeldVersion],
    changed: Mapping[ItemId, GitObjectId],
    fingerprint: Callable[[ItemId, AnyItemContent], GitObjectId],
    *,
    types: TypeModel,
) -> dict[ItemId, MovedVersion]:
    """The items that pin another version of a `changed` item (its ID → the version it has
    now) with those pins moved to that version, and every item that pins one of theirs moved
    with them; only the items that get a new version. Every older pin moves: an item pinned at
    two versions behind is as stale as one behind."""
    references = {item_id: _run_references(held.content, types) for item_id, held in items.items()}
    pins = _older_pins((r for named in references.values() for r in named), changed)
    return _moved(items, references, pins, fingerprint, types=types)


def taken_over(
    items: Mapping[ItemId, HeldVersion],
    item_id: ItemId,
    fingerprint: Callable[[ItemId, AnyItemContent], GitObjectId],
    *,
    types: TypeModel,
) -> dict[ItemId, MovedVersion]:
    """Taking over the versions `items` hold around one item (his 19 Dec 12:20 word): the
    item's own pins to an older version of an item held move to that version, and every pin to
    an older version of the item moves to the version that gives it, carried on by the
    cascade. Other items' pins to what the item takes over stay. Only the items that get a new
    version."""
    held = items[item_id]
    current = {i: version.blob for i, version in items.items()}
    own = _older_pins(_run_references(held.content, types), current)
    taking: dict[ItemId, MovedVersion] = {}
    if own:
        content = with_pins(held.content, own, types)
        taking[item_id] = MovedVersion(content, fingerprint(item_id, content))
        items = {**items, item_id: HeldVersion(taking[item_id].blob, content)}
    references = {i: _run_references(version.content, types) for i, version in items.items()}
    pins = _older_pins(
        (r for named in references.values() for r in named), {item_id: items[item_id].blob}
    )
    return {**taking, **_moved(items, references, pins, fingerprint, types=types)}


def _older_pins(references: Iterable[str], current: Mapping[ItemId, GitObjectId]) -> dict[str, str]:
    """Each reference to another version of an item in `current`, mapped to the version there."""
    pins: dict[str, str] = {}
    for reference in references:
        pinned = VersionRef.parse(reference)
        version = current.get(pinned.item_id)
        if version is not None and pinned.version != version:
            pins[reference] = str(VersionRef(pinned.item_id, version))
    return pins


def _moved(
    items: Mapping[ItemId, HeldVersion],
    references: Mapping[ItemId, tuple[str, ...]],
    pins: dict[str, str],
    fingerprint: Callable[[ItemId, AnyItemContent], GitObjectId],
    *,
    types: TypeModel,
) -> dict[ItemId, MovedVersion]:
    if not pins:
        return {}
    pinning = {item_id: items[item_id] for item_id, named in references.items() if named}

    def stored_or_new(item_id: ItemId, content: AnyItemContent) -> GitObjectId:
        # The stored content keeps its stored version, however its serialisation differs.
        held = pinning[item_id]
        return held.blob if content == held.content else fingerprint(item_id, content)

    moved = repin_to_fixpoint(pinning, pins, stored_or_new, types=types)
    return {
        item_id: version
        for item_id, version in moved.items()
        if version.blob != pinning[item_id].blob
    }


def _run_references(content: AnyItemContent, types: TypeModel) -> tuple[str, ...]:
    """The exact versions a run of the item executes; none for an RDF item."""
    if isinstance(content, OntologyModuleContent | ShapesContent):
        return ()
    return tuple(
        reference
        for _path, reference in structured_references(
            content, {}, purpose=ReferencePurpose.RUN, types=types
        )
    )


def with_pins(content: AnyItemContent, pins: Mapping[str, str], types: TypeModel) -> AnyItemContent:
    """The item with what it depends on moved as `pins` maps it: its exact pins in structured
    fields (`repinned`), and a bindings artifact's library versions through its schema."""
    if isinstance(content, OntologyModuleContent | ShapesContent):
        return content
    if isinstance(content, ArtifactContent):
        content = with_library_pins(content, pins)
    return repinned(content, pins, purpose=ReferencePurpose.RUN, types=types)


def with_library_pins(artifact: ArtifactContent, pins: Mapping[str, str]) -> ArtifactContent:
    """A bindings artifact with its library versions moved as `pins` maps them; any other
    artifact as it is."""
    bindings = project_bindings_of(artifact)
    if bindings is None:
        return artifact
    libraries = {
        library: pins.get(version, version) for library, version in bindings.libraries.items()
    }
    if libraries == bindings.libraries:
        return artifact
    moved = bindings.model_copy(update={"libraries": libraries})
    return artifact.model_copy(update={"content": moved.model_dump(mode="json")})
