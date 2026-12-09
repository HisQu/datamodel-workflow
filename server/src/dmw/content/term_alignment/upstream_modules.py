"""Ontology modules pinned to an upstream file (checks.md TA-2; upstream imports, OM-P-2
and OMQ-8, built provisionally 2026-10-20, awaiting Johannes).

A project that builds on another team's ontology adds each of its files as a module item,
unchanged, and records where it came from in an `artifact` of schema
`dmw-upstream-modules/1` (`application/json`), bound by the role `upstream_modules`. A pin
may bind a file to another item too, a guide as a Markdown artifact or a worked example as a
few-shot example (`upstream_items`, built provisionally 2026-12-03): `module` then names that
item, and the import follows it as it follows a module.

    {"description": "…",
     "transformation": "…",
     "modules": [{"module": "<item id>", "repository": "https://github.com/…",
                  "commit": "<40 hex>", "path": "src/ontology/core.ttl",
                  "sha256": "<64 hex>", "item_sha256": "<64 hex>",
                  "licence": "CC BY 4.0", "ref": "main",
                  "permission": {"granted_by": "…", "granted_on": "2026-12-09",
                                 "scope": "…", "allows_publishing_changes": false}}]}

`permission` is optional: the licensor's permission for a use beyond the licence, with its
scope; only one that allows publishing changes lifts the refusal to publish a version
changed in DMW under a licence that forbids derivatives (`upstream_licences.py`).

`sha256` is the upstream source file's, as UTF-8 with CRLF and CR normalised to LF, like a
reference vocabulary's; for a file with LF line ends it is the hash of its bytes at the
commit. The module item is not those bytes: `transformation` names how it was derived, and
`item_sha256` is the hash of the item's stored `dmw-ontology-module/1` file, so the source
and the derived item are each verifiable.

The terms a pinned module brings are the upstream owner's, so the alignment rules (AL)
leave them out: they are not `dmwt:NewTerm` in the change set that adds or moves the
module's pin to another source file (an import or a repin). Aligning them is a separate,
later Workflow run. A change set that edits a pinned module without moving its pin gets
the full rules, so a local edit cannot slip a new term past them.

Pure: the model and the rules.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import AfterValidator, Field, StringConstraints, ValidationError

from dmw.content.ontology.model_graph import declared_iris, module_release
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_values import DefinitionModel, DefinitionText
from dmw.content.process.label_lists import AbsoluteIri
from dmw.content.project.edit_operations import CreateItem, ReplaceItem
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.reference_texts import ItemIdText
from dmw.kernel.remote_addresses import plain_remote, public_remote

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable

    from pydantic import JsonValue

    from dmw.content.ontology.model_graph import ModelGraph
    from dmw.content.project.edit_operations import ItemEdit

UPSTREAM_MODULES_SCHEMA: Final = "dmw-upstream-modules/1"
UPSTREAM_MODULES_ROLE: Final = "upstream_modules"
MAXIMUM_UPSTREAM_MODULES: Final = 50
_REF_CHARACTERS: Final = re.compile(r"[A-Za-z0-9._/-]{1,200}")
_COMMIT: Final = re.compile(r"[0-9a-f]{40}")


def is_commit(ref: str) -> bool:
    """Whether `ref` names a commit, by its full ID, rather than a branch or tag: the one
    rule for a link's commit, the pins' update and the page's preview."""
    return _COMMIT.fullmatch(ref) is not None


def is_upstream_ref(text: str) -> bool:
    """Whether `text` names a branch, tag or commit as an import may: no leading `-`, no
    `..` or `//`, no trailing `/` or `.`, and nothing a refspec reads (`:`, `^`, `~`, `*`,
    spaces)."""
    return (
        _REF_CHARACTERS.fullmatch(text) is not None
        and not text.startswith(("-", "/"))
        and not text.endswith(("/", "."))
        and ".." not in text
        and "//" not in text
    )


def _upstream_ref(text: str) -> str:
    if not is_upstream_ref(text):
        message = "a ref is a plain branch, tag or commit name"
        raise ValueError(message)
    return text


class LicencePermission(DefinitionModel):
    """The licensor's permission for the project's use of a pinned file beyond what its
    licence allows (built provisionally 2026-12-09, awaiting acceptance). Use within the
    project needs none; only `allows_publishing_changes` lifts the refusal to publish a
    changed copy (`upstream_licences.require_shareable`)."""

    granted_by: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    granted_on: date
    scope: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    """What it covers, in the licensor's terms, and where it is recorded."""
    allows_publishing_changes: bool = False
    """Whether it covers publishing versions changed in DMW; it does not unless it says so."""


class UpstreamModule(DefinitionModel):
    module: ItemIdText
    """The item that holds the file: an ontology module's triples, or another kind's part
    (`upstream_items`). The name is the field's from when only modules were pinned."""
    repository: AbsoluteIri
    commit: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$|^[0-9a-f]{64}$")]
    path: Annotated[
        str, StringConstraints(pattern=r"^[^/\\:\x00-\x1f\x7f][^\\:\x00-\x1f\x7f]{0,499}$")
    ]
    """Relative, without `\\`, `:` or a control character (a Git path may hold one; no pin
    does, Sol round 2)."""
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    """The upstream source file's."""
    item_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = None
    """The module item's stored file's, derived from the source by `transformation`."""
    licence: Annotated[str, StringConstraints(min_length=1, max_length=200)] | None = None
    """As the file declares it, which an import takes (`upstream_licences.py`)."""
    permission: LicencePermission | None = None
    """The licensor's permission beyond the licence; `None` for none."""
    ref: Annotated[str, AfterValidator(_upstream_ref)] | None = None
    """The branch or tag the pin follows, which an import of a newer version reads when the
    person names none (Johannes, 26 Nov, D1); `None` in pins written before it."""

    @property
    def source(self) -> tuple[str, str, str, str]:
        """The upstream file the pin names; only a change to it moves the pin."""
        return (self.repository, self.commit, self.path, self.sha256)


class UpstreamModules(DefinitionModel):
    description: DefinitionText | None = None
    transformation: DefinitionText | None = None
    """How each item was derived from its source file."""
    modules: tuple[UpstreamModule, ...] = Field(max_length=MAXIMUM_UPSTREAM_MODULES)

    def pin_of(self, module: str) -> UpstreamModule | None:
        return next((pin for pin in self.modules if pin.module == module), None)


def require_admissible_pins(pins: UpstreamModules) -> None:
    """Refuse pins a change set may not write (`DEFINITION_INVALID`, naming the module, never
    the address): two pins for one module, or a repository that is not a plain address
    (`plain_remote`): credentials come from external connections, never from a pin. Pins
    already stored are read as they are and shown by `shown_artifact`."""
    require_one_pin_per_module(pins, code=ErrorCode.DEFINITION_INVALID)
    for pin in pins.modules:
        if not plain_remote(pin.repository):
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                f"The pin of module {pin.module} names no plain repository address: an "
                "https:// address without user, password, query or fragment. A private "
                "repository is read through a GitHub connection.",
                details={"rule": "plain_repository", "module": pin.module},
            )


def require_admissible_pin_edits(edits: Iterable[ItemEdit]) -> None:
    """`require_admissible_pins` for every pins artifact the edits write; a pins artifact
    that doesn't follow its schema is refused too (`DEFINITION_INVALID`)."""
    for edit in edits:
        content = edit.content if isinstance(edit, CreateItem | ReplaceItem) else None
        if not isinstance(content, ArtifactContent):
            continue
        if content.schema_name != UPSTREAM_MODULES_SCHEMA:
            continue
        try:
            pins = UpstreamModules.model_validate(content.content)
        except ValidationError as error:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                f"The artifact '{content.name}' does not follow {UPSTREAM_MODULES_SCHEMA}.",
                details={"rule": "upstream_modules_schema"},
            ) from error
        require_admissible_pins(pins)


def shown_artifact(content: ArtifactContent) -> ArtifactContent:
    """`content` as every artifact read shows it to a person or an agent: a pins artifact's
    repositories by `public_remote` (scheme, host and path), so a pin stored before admission
    refused credentials shows none; any other artifact as stored. It reads the JSON as it is,
    so a pins artifact that doesn't follow its schema is shown safely too."""
    if content.schema_name != UPSTREAM_MODULES_SCHEMA or not isinstance(content.content, dict):
        return content
    modules = content.content.get("modules")
    if not isinstance(modules, list):
        return content
    shown: list[JsonValue] = [
        {**pin, "repository": public_remote(repository)}
        if isinstance(pin, dict) and isinstance(repository := pin.get("repository"), str)
        else pin
        for pin in modules
    ]
    return content.model_copy(update={"content": {**content.content, "modules": shown}})


def require_one_pin_per_module(
    pins: UpstreamModules, *, code: ErrorCode = ErrorCode.INVALID_VALUE
) -> None:
    """Refuse pins that name one module twice: which upstream file the module follows, and
    which hashes guard its edits, would depend on which pin a reader takes."""
    seen: set[str] = set()
    for pin in pins.modules:
        if pin.module in seen:
            raise DmwError(
                code,
                f"Two pins name module {pin.module}; each module follows one upstream file.",
                details={"rule": "one_pin_per_module", "module": pin.module},
            )
        seen.add(pin.module)


def moved_pins(base: UpstreamModules | None, head: UpstreamModules | None) -> frozenset[str]:
    """The module item IDs whose pin `head` adds, or moves to another source file, against
    `base`. A new `item_sha256` alone moves nothing: it describes a local edit."""
    if head is None:
        return frozenset()
    return frozenset(
        pin.module
        for pin in head.modules
        if base is None or (old := base.pin_of(pin.module)) is None or old.source != pin.source
    )


def imported_terms(head: ModelGraph, modules: Collection[str]) -> frozenset[str]:
    """The term IRIs that the modules with these item IDs declare at `head`. A term another
    module also declares counts as imported: its owner is upstream."""
    return frozenset(
        iri
        for module in head.modules
        if str(module.reference.item_id) in modules
        for iri in declared_iris(module)
    )


@dataclass(frozen=True, slots=True)
class ModuleUpdate:
    """One module a change set moves to another upstream file: where it comes from, the
    commit before and after, and the release each file names for itself (`owl:versionInfo`),
    which an item name may not say."""

    module: str
    name: str
    item_version: str | None
    """The module item's version at the head (`<item id>@<blob>`); `None` if it holds none."""
    repository: str
    """By `public_remote`: no credentials, ever."""
    old_ref: str | None
    ref: str | None
    old_commit: str | None
    """`None` for a module the change set pins for the first time."""
    new_commit: str
    old_release: str | None
    new_release: str | None
    old_licence: str | None
    licence: str | None
    """The pin's licence before and after: an import takes the one its files declare."""


def changed_pins(base: UpstreamModules | None, head: UpstreamModules | None) -> frozenset[str]:
    """`moved_pins`, and the modules whose pin follows another branch or tag at the same file
    (a ref switch, which an import proposes too)."""
    if head is None:
        return frozenset()
    switched = {
        pin.module
        for pin in head.modules
        if base is not None and (old := base.pin_of(pin.module)) is not None and old.ref != pin.ref
    }
    return moved_pins(base, head) | switched


def module_updates(
    base_pins: UpstreamModules | None,
    head_pins: UpstreamModules | None,
    base: ModelGraph,
    head: ModelGraph,
) -> tuple[ModuleUpdate, ...]:
    """The modules whose pin `head_pins` changes against `base_pins` (`changed_pins`), in pin
    order, each with its releases read from the module's file at the base and the head."""
    moved = changed_pins(base_pins, head_pins)
    if head_pins is None or not moved:
        return ()
    at_base = {str(module.reference.item_id): module for module in base.modules}
    at_head = {str(module.reference.item_id): module for module in head.modules}
    updates: list[ModuleUpdate] = []
    for pin in head_pins.modules:
        if pin.module not in moved:
            continue
        old = base_pins.pin_of(pin.module) if base_pins is not None else None
        before, after = at_base.get(pin.module), at_head.get(pin.module)
        updates.append(
            ModuleUpdate(
                module=pin.module,
                name=after.name if after is not None else pin.path,
                item_version=str(after.reference) if after is not None else None,
                repository=public_remote(pin.repository),
                old_ref=old.ref if old is not None else None,
                ref=pin.ref,
                old_commit=old.commit if old is not None else None,
                new_commit=pin.commit,
                old_release=module_release(before) if before is not None else None,
                new_release=module_release(after) if after is not None else None,
                old_licence=old.licence if old is not None else None,
                licence=pin.licence,
            )
        )
    return tuple(updates)
