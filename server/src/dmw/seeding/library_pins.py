"""Library pins as they were (process-governance.md PG-5): a recorded change set names the
library state its project pinned at the change set's base, and its replay pins the library
there first, so its checks and the Threads bound to its heads resolve library items as they
did when it was made.

A library version is a commit of one server, so a record names it portably: by the
recorded library change set whose merge made it (`after`, the ID its replays carry in
their title), or `None` for the library as its seed loads it (a loader's commit). The pins
are written into the project's bindings artifact as an ordinary change set, which the
server admits as any other pin.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.process import BINDINGS_SCHEMA, ArtifactContent, ProjectBindings
from dmw.content.public.project import read_item_file
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.seeding.api_client import DMW_LIBRARY_NAME
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.loader_change_sets import (
    LOADER_TITLE_PREFIX,
    merge_loader_change_set,
    pin_title,
)
from dmw.seeding.replay_titles import replayed_change_set_id

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.process_seed import ProcessSeed, SeedItem

_CHANGE_SETS_PAGE: Final = 500
"""The change-set listing's page limit; a library with more is refused, not truncated."""


class LibraryPin(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    library: str = Field(min_length=1)
    """The library's project name, as a seed's `libraries` names it."""
    after: str | None
    """The recorded library change set after whose merge the library stood; `None`: the
    library as its seed loads it."""


def library_state(title: str, change_set_id: str) -> str | None:
    """How a pin names the library state a merged change set made: the recorded change set
    a replay stands for, `None` for the loader's own (the library as its seed loads it),
    or the change set itself."""
    recorded = replayed_change_set_id(title)
    if recorded is not None:
        return recorded
    return None if title.startswith(LOADER_TITLE_PREFIX) else change_set_id


@dataclass(frozen=True, slots=True)
class ProjectPins:
    """Where a project seed's replays pin its libraries: its bindings artifact."""

    seed_name: str
    item_id: str
    bindings: ArtifactContent
    """The seed's bindings, from which the artifact is made if a replay needs it first."""

    @classmethod
    def of(cls, seed: ProcessSeed) -> ProjectPins | None:
        """Where a project seed that pins libraries restores their recorded states (PG-5)."""
        item = seed_bindings(seed)
        if not seed.libraries or item is None or not isinstance(item.file.content, ArtifactContent):
            return None
        return cls(seed_name=seed.name, item_id=str(item.file.item_id), bindings=item.file.content)

    def restore(self, api: DmwApiClient, project_id: str, pins: tuple[LibraryPin, ...]) -> None:
        """Pin the libraries as `pins` name them before a replay; a loader change set, so
        no export takes it for history."""
        versions = pinned_versions(api, pins)
        names = [pin.library for pin in pins]
        title = pin_title(self.seed_name, names, as_recorded=True)
        self.write(api, project_id, versions, title=title)

    def write(
        self, api: DmwApiClient, project_id: str, versions: Mapping[str, str], *, title: str
    ) -> bool:
        """Pin exactly `versions` in the project's bindings artifact, as one merged change
        set (`edit`). False if it already pins so."""
        edit = self.edit(api, project_id, versions)
        if edit is None:
            return False
        proposed = api.propose_change_set(project_id, title, [edit], exact_items=True)
        reason = f"{title}, by dmw-seed-processes."
        merge_loader_change_set(api, proposed.change_set.change_set_id, reason)
        return True

    def edit(
        self, api: DmwApiClient, project_id: str, versions: Mapping[str, str]
    ) -> dict[str, JsonValue] | None:
        """The edit pinning exactly `versions` in the project's bindings artifact, keeping its
        roles; making the artifact from the seed's if the project lacks it, binding the seed's
        roles whose items the project holds by now (a binding names an existing item). None if
        it already pins so."""
        reference = api.item_reference(project_id, self.item_id)
        current = (
            self.bindings if reference is None else read_item_file(api.item_file(reference)).content
        )
        if not isinstance(current, ArtifactContent) or current.schema_name != BINDINGS_SCHEMA:
            message = f"Item {self.item_id} is no {BINDINGS_SCHEMA} artifact."
            raise SeedingFailedError(message)
        bindings = ProjectBindings.model_validate(current.content)
        update: dict[str, object] = {"libraries": dict(versions)}
        if reference is None:  # roles stay the project's; a new artifact binds what exists
            update["roles"] = {
                role: item
                for role, item in bindings.roles.items()
                if api.item_reference(project_id, item) is not None
            }
        wanted = bindings.model_copy(update=update)
        if reference is not None and wanted == bindings:
            return None
        content = wanted.model_dump(mode="json")
        edit: dict[str, JsonValue] = {
            "operation": "create" if reference is None else "replace",
            "item_id": self.item_id,
            "content": current.model_copy(update={"content": content}).model_dump(
                mode="json", by_alias=True
            ),
        }
        if reference is not None:
            edit["based_on"] = str(VersionRef.parse(reference).version)
        return edit


def at_latest_libraries(
    api: DmwApiClient,
    project_id: str,
    seed: ProcessSeed,
    target: ProjectPins | None,
    edits: Sequence[JsonValue],
) -> list[JsonValue]:
    """A project seed's first layer with each library it names pinned at its latest version in
    the same change set as its items, which pin the libraries so: the history's replays left
    older library states, and the layer's checks must read the head the load leaves (#286).
    The layer's own edit of the bindings carries the versions, or an edit is added; a project
    the layer gives its bindings first gets them so already (`bindings_for_create`)."""
    if not seed.libraries or target is None:
        return list(edits)
    versions, _ = seed_library_versions(api, seed)
    for edit in edits:
        if isinstance(edit, dict) and edit.get("item_id") == target.item_id:
            artifact = edit.get("content")
            bindings = artifact.get("content") if isinstance(artifact, dict) else None
            if isinstance(bindings, dict):
                held = bindings.get("libraries")
                bindings["libraries"] = {**(held if isinstance(held, dict) else {}), **versions}
            return list(edits)
    if api.item_reference(project_id, target.item_id) is None:
        return list(edits)
    held = target.edit(api, project_id, versions)
    return [*edits] if held is None else [*edits, held]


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


def seed_library_versions(
    api: DmwApiClient, seed: ProcessSeed
) -> tuple[dict[str, str], tuple[str, ...]]:
    """Latest content version of each library `seed` names, and its report lines."""
    versions: dict[str, str] = {}
    pins: list[str] = []
    for library_seed in seed.libraries:
        library = api.library_named(library_seed.project)
        latest = api.project_content(library.id).latest_version
        versions[library.id] = latest
        pins.append(f"{library_seed.project} at {latest}")
    return versions, tuple(pins)


def bindings_for_create(
    api: DmwApiClient, seed: ProcessSeed, content: object
) -> ArtifactContent | None:
    """When a fresh seed creates its bindings artifact and names libraries, fill those
    libraries in that commit so items in the same layer that pin library items resolve
    against the bindings the commit leaves (`pin_admission.py`, PG-5); `None` otherwise."""
    if (
        not seed.libraries
        or not isinstance(content, ArtifactContent)
        or content.schema_name != BINDINGS_SCHEMA
    ):
        return None
    versions, _ = seed_library_versions(api, seed)
    bindings = ProjectBindings.model_validate(content.content)
    wanted = bindings.model_copy(update={"libraries": {**bindings.libraries, **versions}})
    return content.model_copy(update={"content": wanted.model_dump(mode="json")})


def pin_libraries(
    api: DmwApiClient, project_id: str, seed: ProcessSeed, target: ProjectPins | None
) -> tuple[str, ...]:
    """Pin each library the seed names at its latest content version in the project's
    bindings artifact, as one merged change set, a library bump on later runs (PG-5).
    `SeedingFailedError` if the seed has no bindings or a library is not loaded yet."""
    if not seed.libraries:
        return ()
    if target is None:
        message = f"The seed {seed.name} names libraries but has no {BINDINGS_SCHEMA} artifact."
        raise SeedingFailedError(message)
    reference = api.item_reference(project_id, target.item_id)
    if reference is None:
        message = f"The project lacks the seed's bindings artifact {target.item_id}."
        raise SeedingFailedError(message)
    current = read_item_file(api.item_file(reference)).content
    assert isinstance(current, ArtifactContent)  # noqa: S101 - the seed's own item, by ID
    versions, pins = seed_library_versions(api, seed)
    libraries = {**ProjectBindings.model_validate(current.content).libraries, **versions}
    names = [library_seed.project for library_seed in seed.libraries]
    target.write(api, project_id, libraries, title=pin_title(seed.name, names, as_recorded=False))
    return pins


def recorded_pins(api: DmwApiClient, project_id: str, commit: str) -> tuple[LibraryPin, ...]:
    """The library states the project pinned at `commit`, by name; none if it pins none."""
    bindings = _bindings_at(api, project_id, commit)
    if bindings is None or not bindings.libraries:
        return ()
    names = {
        project.id: DMW_LIBRARY_NAME if project.installation_owned else project.name
        for project in api.projects()
    }
    pins = []
    for library_id, version in sorted(bindings.libraries.items()):
        library_commit = str(CollectionVersionRef.parse(version).commit)
        made_by = next(
            (
                change_set
                for change_set in _merged(api, library_id)
                if _merge_commit(change_set) == library_commit
            ),
            None,
        )
        if made_by is None:
            message = f"No merged change set of library {library_id} made its pinned {version}."
            raise SeedingFailedError(message)
        after = library_state(str(made_by["title"]), str(made_by["change_set_id"]))
        pins.append(LibraryPin(library=names[library_id], after=after))
    return tuple(pins)


def pinned_versions(api: DmwApiClient, pins: tuple[LibraryPin, ...]) -> dict[str, str]:
    """Library project ID → the content version on this server each pin names."""
    versions: dict[str, str] = {}
    for pin in pins:
        library = api.library_named(pin.library)
        latest = api.project_content(library.id).latest_version
        if pin.after is None:
            versions[library.id] = latest
            continue
        made_by = next(
            (
                change_set
                for change_set in _merged(api, library.id)
                if pin.after
                in (replayed_change_set_id(str(change_set["title"])), change_set["change_set_id"])
            ),
            None,
        )
        if made_by is None:
            message = f"Library {pin.library} holds no merged replay of change set {pin.after}."
            raise SeedingFailedError(message)
        library_version = CollectionVersionRef(
            CollectionVersionRef.parse(latest).collection_id,
            GitObjectId.parse(str(_merge_commit(made_by))),
        )
        versions[library.id] = str(library_version)
    return versions


def _bindings_at(api: DmwApiClient, project_id: str, commit: str) -> ProjectBindings | None:
    for entry in api.items(project_id, commit):
        if entry.kind != "artifact":
            continue
        content = read_item_file(api.item_file(entry.reference)).content
        if isinstance(content, ArtifactContent) and content.schema_name == BINDINGS_SCHEMA:
            return ProjectBindings.model_validate(content.content)
    return None


def _merged(api: DmwApiClient, project_id: str) -> list[dict[str, JsonValue]]:
    listed = api.json(
        "GET",
        f"/projects/{project_id}/content/change-sets",
        query={"state": "merged", "limit": str(_CHANGE_SETS_PAGE)},
    )
    change_sets = (
        [entry for entry in listed if isinstance(entry, dict)] if isinstance(listed, list) else []
    )
    if len(change_sets) >= _CHANGE_SETS_PAGE:
        message = f"Library {project_id} has more than {_CHANGE_SETS_PAGE} merged change sets."
        raise SeedingFailedError(message)
    return change_sets


def _merge_commit(change_set: dict[str, JsonValue]) -> str | None:
    merge = change_set.get("merge")
    return str(merge["merge_commit"]) if isinstance(merge, dict) else None
