"""Which terms each connected item uses, at a change set's head (reviews.md R-5).
Synchronous: reads files through the version store and parses them.

Few-shot examples, competency questions, shapes, label lists and other ontology modules use
terms directly. Prompts use the changed terms whose full IRI their text contains. Steps
and Workflows are connected through what they pin: a step uses what its pinned prompt
version uses, a Workflow what its pinned step versions use.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.conflicts.model import FindingItem
from dmw.content.domain.project_items import (
    CompetencyQuestionVersion,
    DerivationRuleVersion,
    FewShotExampleVersion,
    ProcessItemVersion,
    RdfItemVersion,
)
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_references import ReferencePurpose, structured_references
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.prompts import PromptContent
from dmw.content.process.skills import BundledTool, SkillContent
from dmw.content.process.step_responses import offered_talk
from dmw.content.process.steps import AgentStepDefinition, HumanStepDefinition, StepContent
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.process.workflows import WorkflowContent, pinned_versions
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import list_item_files, read_item_version
from dmw.content.rdf.sparql_terms import sparql_terms
from dmw.content.rdf.terms import Iri
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.domain.project_items import ProjectItemVersion
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.rdf.canonical_graphs import CanonicalGraph
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


@dataclass(frozen=True, slots=True)
class ItemUsage:
    """The changed terms one connected item uses, and through what, if indirectly."""

    item: FindingItem
    terms: frozenset[str]
    via: Mapping[str, VersionRef]
    """For steps and Workflows: per term, the pinned version that uses it."""


def connected_item_usages(  # noqa: PLR0913 - how the head is read and what changed
    store: VersionStore,
    head: GitObjectId,
    *,
    codec: ItemFileCodec,
    types: TypeModel,
    changed_terms: frozenset[str],
    own_changes: Mapping[ItemId, frozenset[str]],
) -> list[ItemUsage]:
    """Every item at `head` that uses a changed term. `own_changes` are, per ontology
    module, the terms its own diff changed: a module is not connected to its own change.
    `types` are the data types at `head`, which an agent step's declared defaults are read
    against."""
    reader = _PinnedReader(store, codec, types, changed_terms)
    usages: list[ItemUsage] = []
    for item_file in list_item_files(store, head):
        reference = VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
        version = reader.version(reference)
        if version is None:
            continue
        used, via = reader.terms_of(version)
        used = used & changed_terms
        if isinstance(version, RdfItemVersion) and version.kind is ProjectItemKind.ONTOLOGY_MODULE:
            used -= own_changes.get(reference.item_id, frozenset())
        if used:
            usages.append(ItemUsage(item=finding_item_of(version), terms=frozenset(used), via=via))
    return usages


def stating_items(
    store: VersionStore, head: GitObjectId, *, codec: ItemFileCodec, subjects: frozenset[str]
) -> list[ItemUsage]:
    """Every item at `head` whose graph states something about one of `subjects`, as the
    subject of a triple: an ontology module, a shapes graph or a few-shot example's output.
    What a failing consistency check is about is stated there, so these are the items that
    assert the individuals in contradiction (reviews.md R-3)."""
    usages: list[ItemUsage] = []
    for item_file in list_item_files(store, head):
        reference = VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
        match read_item_version(store, reference, codec):
            case RdfItemVersion(turtle=turtle) as version:
                graph = codec.rdf.graph_of_turtle(turtle)
            case FewShotExampleVersion(content=example) as version:
                graph = codec.rdf.graph_of_turtle(example.output_turtle)
            case _:
                continue
        stated = subjects & {
            triple.subject.value for triple in graph.triples if isinstance(triple.subject, Iri)
        }
        if stated:
            usages.append(ItemUsage(item=finding_item_of(version), terms=stated, via={}))
    return usages


class _PinnedReader:
    """Reads item versions by reference, so pinned versions are read as pinned."""

    __slots__ = ("_changed_terms", "_codec", "_store", "_types")

    def __init__(
        self,
        store: VersionStore,
        codec: ItemFileCodec,
        types: TypeModel,
        changed_terms: frozenset[str],
    ) -> None:
        self._store = store
        self._codec = codec
        self._types = types
        self._changed_terms = changed_terms

    def version(self, reference: VersionRef) -> ProjectItemVersion | None:
        return read_item_version(self._store, reference, self._codec)

    def terms_of(self, version: ProjectItemVersion) -> tuple[frozenset[str], dict[str, VersionRef]]:
        """The terms the version uses, and for indirect uses the pinned version per term."""
        match version:
            case RdfItemVersion(turtle=turtle):
                return _graph_iris(self._codec.rdf.graph_of_turtle(turtle)), {}
            case FewShotExampleVersion(content=example):
                return _graph_iris(self._codec.rdf.graph_of_turtle(example.output_turtle)), {}
            case CompetencyQuestionVersion(content=question):
                return (sparql_terms(question.sparql) if question.sparql else frozenset()), {}
            case DerivationRuleVersion(content=rule):
                return sparql_terms(rule.sparql), {}
            case ProcessItemVersion(content=content):
                return self._process_terms(content)

    def _process_terms(  # noqa: PLR0911 - one case per item kind
        self, content: ProcessContent
    ) -> tuple[frozenset[str], dict[str, VersionRef]]:
        match content:
            case PromptContent(text=text):
                return frozenset(term for term in self._changed_terms if term in text), {}
            case LabelListContent(labels=labels):
                return frozenset(iri for label in labels for iri in label.ontology_terms), {}
            case StepContent(definition=AgentStepDefinition()):
                return self._through(
                    VersionRef.parse(text)
                    for _path, text in structured_references(
                        content, {}, purpose=ReferencePurpose.RUN, types=self._types
                    )
                )
            case StepContent(definition=ToolStepDefinition(tool_reference=VersionRef() as tool)):
                return self._through((tool,))
            case StepContent(definition=TalkStepDefinition(prompt=prompt)):
                return self._through((VersionRef.parse(prompt),))
            case StepContent(definition=HumanStepDefinition(response=response)) if (
                talk := offered_talk(response)
            ) is not None:
                return self._through((VersionRef.parse(talk),))
            case WorkflowContent(steps=steps):
                return self._through(
                    VersionRef.parse(pinned) for step in steps for pinned in pinned_versions(step)
                )
            case SkillContent(body=body, files=files):
                named = self._named_in(body)
                via_terms, via = self._through(
                    VersionRef.parse(bundled.tool)
                    for bundled in files
                    if isinstance(bundled, BundledTool)
                )
                return named | via_terms, via
            case ToolContent(code=code):
                return self._named_in(code), {}
            case ArtifactContent(content=artifact_content):
                text = (
                    artifact_content
                    if isinstance(artifact_content, str)
                    else compact_json_text(artifact_content)
                )
                return self._named_in(text), {}
            case _:
                return frozenset(), {}

    def _named_in(self, text: str) -> frozenset[str]:
        """The changed terms a text names literally (prompts, skills, tools, artifacts)."""
        return frozenset(term for term in self._changed_terms if term in text)

    def _through(
        self, pinned: Iterable[VersionRef]
    ) -> tuple[frozenset[str], dict[str, VersionRef]]:
        via: dict[str, VersionRef] = {}
        for reference in pinned:
            version = self.version(reference)
            if version is None:
                continue
            terms, _ = self.terms_of(version)
            for term in sorted(terms & self._changed_terms):
                via.setdefault(term, reference)
        return frozenset(via), via


def _graph_iris(graph: CanonicalGraph) -> frozenset[str]:
    return frozenset(
        term.value
        for triple in graph.triples
        for term in (triple.subject, triple.predicate, triple.object)
        if isinstance(term, Iri) and term.is_domain_term()
    )


def finding_item_of(version: ProjectItemVersion) -> FindingItem:
    match version:
        case RdfItemVersion(name=name):
            display_name = name
        case CompetencyQuestionVersion(content=question):
            display_name = question.question
        case (
            FewShotExampleVersion(content=example)
            | DerivationRuleVersion(content=example)
            | ProcessItemVersion(content=example)
        ):
            display_name = example.name
    return FindingItem(
        kind=version.kind,
        item_id=version.reference.item_id,
        name=display_name,
        reference=version.reference,
    )
