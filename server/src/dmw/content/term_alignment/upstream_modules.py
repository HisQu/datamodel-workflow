"""Ontology modules pinned to an upstream file (checks.md TA-2; upstream imports, OM-P-2
and OMQ-8, built provisionally 2026-10-20, awaiting Johannes).

A project that builds on another team's ontology adds each of its files as a module item,
unchanged, and records where it came from in an `artifact` of schema
`dmw-upstream-modules/1` (`application/json`), bound by the role `upstream_modules`:

    {"description": "…",
     "transformation": "…",
     "modules": [{"module": "<item id>", "repository": "https://github.com/…",
                  "commit": "<40 hex>", "path": "src/ontology/core.ttl",
                  "sha256": "<64 hex>", "item_sha256": "<64 hex>",
                  "licence": "CC BY 4.0", "ref": "main"}]}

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

Pure: the model and the rule.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import AfterValidator, Field, StringConstraints

from dmw.content.ontology.model_graph import declared_iris
from dmw.content.process.definition_values import DefinitionModel, DefinitionText
from dmw.content.process.label_lists import AbsoluteIri
from dmw.kernel.reference_texts import ItemIdText

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.content.ontology.model_graph import ModelGraph

UPSTREAM_MODULES_SCHEMA: Final = "dmw-upstream-modules/1"
UPSTREAM_MODULES_ROLE: Final = "upstream_modules"
MAXIMUM_UPSTREAM_MODULES: Final = 50
_REF_CHARACTERS: Final = re.compile(r"[A-Za-z0-9._/-]{1,200}")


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


class UpstreamModule(DefinitionModel):
    module: ItemIdText
    """The ontology module item that holds the file's triples."""
    repository: AbsoluteIri
    commit: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$|^[0-9a-f]{64}$")]
    path: Annotated[str, StringConstraints(pattern=r"^[^/\\:][^\\:]{0,499}$")]
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    """The upstream source file's."""
    item_sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None = None
    """The module item's stored file's, derived from the source by `transformation`."""
    licence: Annotated[str, StringConstraints(min_length=1, max_length=200)] | None = None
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
    """How each module item was derived from its source file."""
    modules: tuple[UpstreamModule, ...] = Field(max_length=MAXIMUM_UPSTREAM_MODULES)

    def pin_of(self, module: str) -> UpstreamModule | None:
        return next((pin for pin in self.modules if pin.module == module), None)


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
