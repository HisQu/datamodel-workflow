"""The versioned resources a process is checked and fed with, in the process graph (audit
Q08): ontology modules, shapes graphs, competency questions, few-shot examples and
derivation rules. Pure.

The graph states each such version's class, its item, its name, its file digest
(`dmwp:fileDigest`), the item's module (`dmwp:isPartOf`) and the item's lifecycle (these kinds
keep no lifecycle field, so their items are active). Not `dmwp:contentDigest` and not
`dmwp:inModule`: those mark the process items the graph describes, which DMW's shapes and a
project's own shapes judge (a description, curators, orphans), so they would start judging
these kinds and block merges they let through before. What a step reads of them is a pin or
a floating binding (`pin_triples.py`, `binding_triples.py`), which now ends at a version or
item of a known kind. What a shapes graph checks or a question asks stays in the item. Only the
readers' graph states them (`process_graph.GraphUse`): shapes that target `dmwp:Item` or
`dmwp:ItemVersion` by class would judge them too.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.item_classes import KIND_CLASSES, LIFECYCLE_STATES
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.lifecycle import LifecycleState
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.derivation_rule_files import (
    derivation_rule_body,
    parse_derivation_rule,
)
from dmw.content.project.few_shot_example_files import parse_few_shot_example
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.rdf_item_files import rdf_item_body, read_rdf_item_header
from dmw.kernel.digests import sha256_digest
from dmw.kernel.json_forms import jcs_digest
from dmw.kernel.rdf import Literal, Quad
from dmw.kernel.rdf_vocabularies import OWL, RDF_TYPE, SCHEMA

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.rdf import Iri
    from dmw.kernel.refs import VersionRef

RESOURCE_KINDS: Final = frozenset(
    {
        ProjectItemKind.ONTOLOGY_MODULE,
        ProjectItemKind.SHAPES,
        ProjectItemKind.COMPETENCY_QUESTION,
        ProjectItemKind.FEW_SHOT_EXAMPLE,
        ProjectItemKind.DERIVATION_RULE,
    }
)
"""The item kinds besides the process kinds that the process graph describes (Q08)."""


@dataclass(frozen=True, slots=True)
class DescribedResource:
    """A version of a `RESOURCE_KINDS` item, as the graph names it."""

    reference: VersionRef
    kind: ProjectItemKind
    name: str
    file_digest: str
    """Of the stored content without its header and name (`dmwp:fileDigest`): the Turtle body
    of an RDF item, the SPARQL of a derivation rule; of a JSON item, its stored fields but the
    header and the name, as RFC 8785 text."""


def described_resource(
    reference: VersionRef, kind: ProjectItemKind, content: bytes
) -> DescribedResource:
    """The stored file of a `RESOURCE_KINDS` item of `kind`, as the graph names it; the
    parsers' own `STORED_CONTENT_INVALID` for a file that is none."""
    match kind:
        case ProjectItemKind.COMPETENCY_QUESTION:
            name = parse_competency_question(content).content.question
            return DescribedResource(reference, kind, name, _json_digest(content, "question"))
        case ProjectItemKind.FEW_SHOT_EXAMPLE:
            name = parse_few_shot_example(content).content.name
            return DescribedResource(reference, kind, name, _json_digest(content, "name"))
        case ProjectItemKind.DERIVATION_RULE:
            name = parse_derivation_rule(content).content.name
            body = derivation_rule_body(content)
            return DescribedResource(reference, kind, name, sha256_digest(body))
        case _:
            name = read_rdf_item_header(content).name
            return DescribedResource(reference, kind, name, sha256_digest(rdf_item_body(content)))


def _json_digest(content: bytes, name_field: str) -> str:
    """The stored fields as stored, but the header (`format`, `item_id`) and the name, as
    RFC 8785 text. `content` has passed its format's parser."""
    fields = json.loads(content)
    for header_field in ("format", "item_id", name_field):
        del fields[header_field]
    return jcs_digest(fields)


def resource_quads(
    resource: DescribedResource, module: Iri, iris: InstanceIris, graph: Iri
) -> Iterator[Quad]:
    """The version, its item, the item's module and its state."""
    subject = iris.item_version(resource.reference)
    item = iris.item(resource.reference.item_id)
    yield Quad(subject, RDF_TYPE, KIND_CLASSES[resource.kind], graph)
    yield Quad(subject, RDF_TYPE, item, graph)
    yield Quad(subject, DMWP.term("versionOf"), item, graph)
    yield Quad(subject, SCHEMA["name"], Literal(resource.name), graph)
    yield Quad(subject, DMWP.term("fileDigest"), Literal(resource.file_digest), graph)
    yield Quad(item, DMWP.term("isPartOf"), module, graph)
    yield Quad(item, RDF_TYPE, DMWP.term("Item"), graph)
    yield Quad(item, RDF_TYPE, OWL["Class"], graph)
    yield Quad(item, DMWP.term("lifecycle"), LIFECYCLE_STATES[LifecycleState.ACTIVE], graph)
