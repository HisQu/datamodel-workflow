"""What a process item version binds, in the process ontology (process-governance.md PG-5):
a step's or tool step's placeholder and input selectors, a skill's bundled artifact, and a
bindings artifact's roles. Each binding is a `dmwp:Binding` with its `dmwp:key`, names the
item, the item version or the role it reads, and, where a selector fills it, the selector's
kind (a `dmwp:SelectorKind` term) and format version. Pure, as `item_triples.py`, which calls
it for the version it writes."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.definition_values import (
    FloatingItemSelector,
    PinnedItemSelector,
    RoleItemSelector,
)
from dmw.content.process.graph.item_terms import SELECTOR_KINDS
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.selectors import SelectorKind, item_selectors_of
from dmw.content.process.step_inputs import SelectorSource
from dmw.kernel.ids import ItemId
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import XSD_INTEGER

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.bindings import ProjectBindings
    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.process.graph.version_triples import VersionTriples
    from dmw.content.process.selectors import Selector
    from dmw.content.process.step_inputs import PlaceholderSource
    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.rdf import Iri


def selector_bindings(
    triples: VersionTriples,
    subject: Iri,
    sources: Mapping[str, PlaceholderSource],
    iris: InstanceIris,
) -> None:
    """A binding for each placeholder or input a selector fills."""
    for name, source in sorted(sources.items()):
        if isinstance(source, SelectorSource):
            _binding(triples, subject, name, source.selector, iris)


def _binding(
    triples: VersionTriples, subject: Iri, name: str, selector: Selector, iris: InstanceIris
) -> None:
    binding = subject.child("bindings", name)
    triples.types(binding, DMWP.term("Binding"))
    triples.add(subject, DMWP.term("binds"), binding)
    triples.add(binding, DMWP.term("key"), Literal(name))
    triples.add(binding, DMWP.term("hasSelectorKind"), SELECTOR_KINDS[SelectorKind(selector.kind)])
    triples.add(binding, DMWP.term("selectorVersion"), Literal(str(selector.version), XSD_INTEGER))
    for item_selector in item_selectors_of(selector):
        bind_target(triples, binding, item_selector, iris)


def bind_target(
    triples: VersionTriples, binding: Iri, selector: ItemSelector, iris: InstanceIris
) -> None:
    """What a binding reads: an item (floating), an item version (pinned) or a role."""
    match selector:
        case FloatingItemSelector():
            triples.add(binding, DMWP.term("bindsItem"), iris.item(selector.item_id))
        case PinnedItemSelector():
            target = iris.item_version(selector.reference)
            triples.add(target, DMWP.term("versionOf"), iris.item(selector.item_id))
            triples.add(binding, DMWP.term("bindsItem"), target)
        case RoleItemSelector():
            triples.add(binding, DMWP.term("bindsRole"), _role(triples, selector.role, iris))


def role_iri(iris: InstanceIris, name: str) -> Iri:
    """A role, by name: one name means one data slot across libraries (PG-5)."""
    return iris.base.child("roles", name)


def _role(triples: VersionTriples, name: str, iris: InstanceIris) -> Iri:
    role = role_iri(iris, name)
    triples.types(role, DMWP.term("Role"))
    triples.add(role, DMWP.term("key"), Literal(name))
    return role


def project_bindings(
    triples: VersionTriples, subject: Iri, bindings: ProjectBindings, iris: InstanceIris
) -> None:
    """A bindings artifact: each role it fills, and the item it fills it with (PG-5); no
    selector fills it, so it has no selector kind. Its library pins belong to the module
    (`process_graph.py`, `dmwp:dependsOn`)."""
    for name, target in sorted(bindings.roles.items()):
        binding = subject.child("bindings", name)
        triples.types(binding, DMWP.term("Binding"))
        triples.add(subject, DMWP.term("binds"), binding)
        triples.add(binding, DMWP.term("key"), Literal(name))
        triples.add(binding, DMWP.term("bindsRole"), _role(triples, name, iris))
        triples.add(binding, DMWP.term("bindsItem"), iris.item(ItemId.parse(target)))
    for workflow in sorted(set(bindings.workflows)):
        triples.add(subject, DMWP.term("bindsWorkflow"), iris.item(ItemId.parse(workflow)))
