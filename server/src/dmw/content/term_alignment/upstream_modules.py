"""Ontology modules pinned to an upstream file (checks.md TA-2; the RG ontology move's OM-P-2
and OMQ-8, built provisionally 2026-10-20, awaiting Johannes).

A project that builds on another team's ontology adds each of its files as a module item,
unchanged, and records where it came from in an `artifact` of schema
`dmw-upstream-modules/1` (`application/json`), bound by the role `upstream_modules`:

    {"description": "…",
     "modules": [{"module": "<item id>", "repository": "https://github.com/…",
                  "commit": "<40 hex>", "path": "src/ontology/fco.ttl",
                  "sha256": "<64 hex>", "licence": "CC BY 4.0"}]}

`sha256` is the upstream file's, as UTF-8 with CRLF and CR normalised to LF, like a
reference vocabulary's. The terms a pinned module brings are the upstream owner's, so the
alignment rules (AL) leave them out: they are not `dmwt:NewTerm` in the change set that
adds or moves the module's pin (an import or a repin). Aligning them is a separate,
later Workflow run. A change set that edits a pinned module without moving its pin gets
the full rules, so a local edit cannot slip a new term past them.

Pure: the model and the rule.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Final

from pydantic import Field, StringConstraints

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


class UpstreamModule(DefinitionModel):
    module: ItemIdText
    """The ontology module item that holds the file's triples."""
    repository: AbsoluteIri
    commit: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$|^[0-9a-f]{64}$")]
    path: Annotated[str, StringConstraints(pattern=r"^[^/\\:][^\\:]{0,499}$")]
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    licence: Annotated[str, StringConstraints(min_length=1, max_length=200)] | None = None


class UpstreamModules(DefinitionModel):
    description: DefinitionText | None = None
    modules: tuple[UpstreamModule, ...] = Field(max_length=MAXIMUM_UPSTREAM_MODULES)

    def pin_of(self, module: str) -> UpstreamModule | None:
        return next((pin for pin in self.modules if pin.module == module), None)


def moved_pins(base: UpstreamModules | None, head: UpstreamModules | None) -> frozenset[str]:
    """The module item IDs whose pin `head` adds or changes against `base`."""
    if head is None:
        return frozenset()
    return frozenset(
        pin.module for pin in head.modules if base is None or base.pin_of(pin.module) != pin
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
