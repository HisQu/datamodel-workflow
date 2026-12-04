"""Project bindings: which library versions a project pins, and which of its own items
fill the roles library items read (process-governance.md PG-5, ADR-0021).

An `artifact` of schema `dmw-bindings/1` (`application/json`), at most one per project:

    {"module": "project",
     "libraries": {"<library project id>": "<content collection id>@<commit>"},
     "roles": {"corpus_description": "<item id>", "label_list": "<item id>"},
     "workflows": ["<library Workflow item id>"],
     "starters": {"segmentation_rules": "<item id>"}}

- `module` says what the project is: a `project` runs library items with its own data; a
  `library` holds generic items that read data only by role (PS-4) and that other
  projects pin. Projects depend on libraries, never the reverse (PS-11).
- `libraries` pins each library's content version exactly, like `owl:imports` of a
  version IRI. A library bump is a reviewed edit of this map.
- `roles` floats: a `{"role": …}` selector resolves to the bound item's version at the
  Thread's content version, as `{"item": …}` would.
- `workflows` names the library Workflows the project runs (optional). PCQ-5 checks the
  roles of these and of the project's own Workflows, not of every library Workflow
  (built provisionally 2026-10-21, awaiting acceptance). Deriving a named Workflow puts the
  project's copy in its place (PK-12).
- `starters`, only in a library's bindings (optional): for a role its items read, the
  library's own artifact a new project starts from. A project created with the library
  pinned gets a copy of it as its own item, `derived_from` the library version, bound to
  the role, and changes it by change set like any item (F16; built provisionally
  2026-10-27, awaiting acceptance). A project that pins the library later binds its own.
  In a library's bindings, `workflows` names the library Workflows such a project runs;
  they become the new project's `workflows`, which Workflow pickers offer first.
- `maintained` (optional, ADR-0044): `{"<role>": {"step": "<step id>@<version>", "output":
  "<output>", "parameters": {…}}}`. The item bound to the role is kept up to date by that
  tool step: a change set that moves what it reads rebuilds it, and only that rebuild writes
  it (`maintained_items.py`). Each maintained role is bound, and no two name one item.
- `example_cut_off` (optional, none by default): `{"module": "<item id>", "version": "2.0.0"}`,
  one labelled version of one of the project's ontology modules (ADR-0033). An accepted
  example counts only if its last change was committed at or after the merge of that version
  (vector-search.md V-7; Q-OS-5, accepted by Johannes, 2026-10-27).

Pure: the model and the rules on its values. Whether a pin or a target exists is checked
where the repository is read (`definition_checks.py`, `services/project_libraries.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self

from pydantic import Field, JsonValue, model_validator

from dmw.content.process.definition_values import DefinitionModel, KeyName, RoleName
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.reference_texts import (
    CollectionVersionRefText,
    ItemIdText,
    ProjectIdText,
    VersionRefText,
)
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.artifacts import ArtifactContent

BINDINGS_SCHEMA: Final = "dmw-bindings/1"
MAXIMUM_LIBRARIES: Final = 20
MAXIMUM_ROLES: Final = 200


class ModuleKind(StrEnum):
    """What a project's process items are to others (PG-5)."""

    PROJECT = "project"
    LIBRARY = "library"


class ExampleCutOff(DefinitionModel):
    module: ItemIdText
    version: str = Field(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
    """The module's version label, as ADR-0033 writes it."""


class MaintainedItem(DefinitionModel):
    """How a role's item is kept up to date (ADR-0044): the tool step that builds it, its
    output, and the parameters the rebuild runs it with."""

    step: VersionRefText
    output: KeyName
    parameters: dict[KeyName, JsonValue] = Field(default_factory=dict, max_length=50)


class ProjectBindings(DefinitionModel):
    module: ModuleKind = ModuleKind.PROJECT
    libraries: dict[ProjectIdText, CollectionVersionRefText] = Field(
        default_factory=dict, max_length=MAXIMUM_LIBRARIES
    )
    roles: dict[RoleName, ItemIdText] = Field(default_factory=dict, max_length=MAXIMUM_ROLES)
    workflows: tuple[ItemIdText, ...] = Field(default=(), max_length=MAXIMUM_ROLES)
    """The library Workflows the project runs, whose roles it must bind (PCQ-5)."""
    starters: dict[RoleName, ItemIdText] = Field(default_factory=dict, max_length=MAXIMUM_ROLES)
    """A library's starter artifact per role, copied into a project created with it."""
    example_cut_off: ExampleCutOff | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """Accepted examples last changed before this module version do not count."""
    maintained: dict[RoleName, MaintainedItem] = Field(
        default_factory=dict, max_length=MAXIMUM_ROLES
    )
    """The roles whose items a tool step keeps up to date (ADR-0044)."""

    @model_validator(mode="after")
    def _starters_belong_to_a_library(self) -> Self:
        if self.starters and self.module is not ModuleKind.LIBRARY:
            message = "only a library's bindings name starters"
            raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _maintained_roles_name_one_item_each(self) -> Self:
        unbound = sorted(role for role in self.maintained if role not in self.roles)
        if unbound:
            message = f"a maintained role must be bound: {', '.join(unbound)}"
            raise ValueError(message)
        targets = [self.roles[role] for role in self.maintained]
        if len(set(targets)) != len(targets):
            message = "two maintained roles name the same item"
            raise ValueError(message)
        return self

    def maintained_targets(self) -> Mapping[ItemId, str]:
        """Each maintained item and the role that maintains it."""
        return {ItemId.parse(self.roles[role]): role for role in self.maintained}

    @property
    def library_versions(self) -> Mapping[ProjectId, CollectionVersionRef]:
        return {
            ProjectId.parse(project): CollectionVersionRef.parse(version)
            for project, version in self.libraries.items()
        }

    def bound_item(self, role: str) -> ItemId | None:
        """The item bound to `role`; `None` if the project binds no item to it."""
        target = self.roles.get(role)
        return None if target is None else ItemId.parse(target)

    def with_workflow_switched(self, old: ItemId, new: ItemId) -> Self:
        """These bindings with `new` in the place of `old` in `workflows`: the project runs its
        own Workflow derived from a library's where it ran the library's (ADR-0037 D2)."""
        return self.model_copy(
            update={
                "workflows": tuple(
                    str(new) if workflow == str(old) else workflow for workflow in self.workflows
                )
            }
        )


@dataclass(frozen=True, slots=True)
class BindingsAt:
    """A project's bindings artifact at one content version."""

    reference: VersionRef
    bindings: ProjectBindings


@dataclass(frozen=True, slots=True)
class UnavailableLibrary:
    """A library version the project pins that a reference search could not read: its
    repository is missing or fails, or the search reached its limit. A resolution
    diagnostic, never "the item is absent" (PG-5)."""

    library: ProjectId
    version: CollectionVersionRef
    reason: str

    @property
    def message(self) -> str:
        return (
            f"The library {self.library} at {self.version}, which this project pins, cannot "
            f"be searched: {self.reason}."
        )


class LibraryUnavailableError(DmwError):
    """`DEPENDENCY_UNAVAILABLE`: a pinned library could not be searched; `unavailable`
    says which and why. Definition checks report it at the reference instead."""

    def __init__(self, unavailable: UnavailableLibrary, *, cause: BaseException | None) -> None:
        super().__init__(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            unavailable.message,
            details={
                "resource_kind": "library",
                "library": str(unavailable.library),
                "library_version": str(unavailable.version),
            },
            cause=cause,
        )
        self.unavailable = unavailable


def module_of(bindings: ProjectBindings | None) -> ModuleKind:
    """The module kind the bindings declare; a project without bindings is a project."""
    return ModuleKind.PROJECT if bindings is None else bindings.module


def project_bindings_of(artifact: ArtifactContent) -> ProjectBindings | None:
    """The artifact's bindings if it is of schema `dmw-bindings/1`, else `None`."""
    if artifact.schema_name != BINDINGS_SCHEMA:
        return None
    return ProjectBindings.model_validate(artifact.content)
