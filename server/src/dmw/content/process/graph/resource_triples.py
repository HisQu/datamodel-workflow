"""The versioned resources a process is checked and fed with, in the process graph (audit
Q08): ontology modules, shapes graphs, competency questions, few-shot examples and
derivation rules. Pure.

The graph describes each such version as it describes a process item's: its class, its
item, its name and its content digest, and the item's lifecycle and module (`process_graph.py`
adds the module and curators). These kinds keep no lifecycle field, so their items are active.
What a step reads of them is a pin or a floating binding (`pin_triples.py`,
`binding_triples.py`), which now ends at a version or item the graph describes. What a shapes
graph checks or a question asks stays in the item: no competency question asks it yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.item_classes import KIND_CLASSES, LIFECYCLE_STATES
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.lifecycle import LifecycleState
from dmw.content.project.competency_question_files import parse_competency_question
from dmw.content.project.derivation_rule_files import parse_derivation_rule
from dmw.content.project.few_shot_example_files import parse_few_shot_example
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.rdf_item_files import rdf_item_body, read_rdf_item_header
from dmw.kernel.digests import sha256_digest
from dmw.kernel.json_forms.rfc8785 import jcs_digest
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
    digest: str
    """Of the content without its ID and name, so equal content has an equal digest (PS-10):
    an RDF item's Turtle body, a JSON item's canonical JSON."""


def described_resource(
    reference: VersionRef, kind: ProjectItemKind, content: bytes
) -> DescribedResource:
    """The stored file of a `RESOURCE_KINDS` item of `kind`, as the graph names it; the
    parsers' own `STORED_CONTENT_INVALID` for a file that is none."""
    match kind:
        case ProjectItemKind.COMPETENCY_QUESTION:
            question = parse_competency_question(content).content
            return DescribedResource(
                reference, kind, question.question, jcs_digest(question.model_dump(mode="json"))
            )
        case ProjectItemKind.FEW_SHOT_EXAMPLE:
            example = parse_few_shot_example(content).content
            digest = jcs_digest(example.model_dump(mode="json", exclude={"name"}))
            return DescribedResource(reference, kind, example.name, digest)
        case ProjectItemKind.DERIVATION_RULE:
            rule = parse_derivation_rule(content).content
            digest = jcs_digest(rule.model_dump(mode="json", exclude={"name"}))
            return DescribedResource(reference, kind, rule.name, digest)
        case _:
            header = read_rdf_item_header(content)
            digest = sha256_digest(rdf_item_body(content))
            return DescribedResource(reference, kind, header.name, digest)


def resource_quads(resource: DescribedResource, iris: InstanceIris, graph: Iri) -> Iterator[Quad]:
    """The version, its item and the item's state."""
    subject = iris.item_version(resource.reference)
    item = iris.item(resource.reference.item_id)
    yield Quad(subject, RDF_TYPE, KIND_CLASSES[resource.kind], graph)
    yield Quad(subject, RDF_TYPE, item, graph)
    yield Quad(subject, DMWP.term("versionOf"), item, graph)
    yield Quad(subject, SCHEMA["name"], Literal(resource.name), graph)
    yield Quad(subject, DMWP.term("contentDigest"), Literal(resource.digest), graph)
    yield Quad(item, RDF_TYPE, DMWP.term("Item"), graph)
    yield Quad(item, RDF_TYPE, OWL["Class"], graph)
    yield Quad(item, DMWP.term("lifecycle"), LIFECYCLE_STATES[LifecycleState.ACTIVE], graph)
