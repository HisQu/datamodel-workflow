"""Every item kind's file, written and read in one place (D-4, D-9, D-10, W-1, W-2).

Writing gives the one canonical file of a content; reading tells the kind from the file
itself and checks it belongs to the item the reference names (D-2). Synchronous: RDF
parsing is CPU work for a worker thread.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dmw.content.domain.project_items import (
    CompetencyQuestionVersion,
    DerivationRuleVersion,
    FewShotExampleVersion,
    ProcessItemVersion,
    RdfItemVersion,
)
from dmw.content.process.definition_files import (
    is_definition_file,
    parse_definition,
    serialise_definition,
)
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.skills import SkillContent
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import ToolContent
from dmw.content.process.translations import translated_name
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.competency_question_files import (
    parse_competency_question,
    serialise_competency_question,
)
from dmw.content.project.derivation_rule_files import (
    is_derivation_rule_file,
    parse_derivation_rule,
    serialise_derivation_rule,
)
from dmw.content.project.few_shot_example_files import (
    is_few_shot_example_file,
    parse_few_shot_example,
    serialise_few_shot_example,
)
from dmw.content.project.item_contents import (
    CheckedGraph,
    CompetencyQuestionContent,
    DerivationRuleContent,
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.kernel.checks import InferenceMode
from dmw.kernel.config import shipped_capability_vocabulary
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.domain.project_items import ProjectItemVersion
    from dmw.content.process.definition_files import DefinitionLimits
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.rdf_item_files import RdfItemCodec
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId

_JSON_OBJECT_START = b"{"


@dataclass(frozen=True, slots=True)
class ItemFileCodec:
    rdf: RdfItemCodec
    definition_limits: DefinitionLimits
    capability_vocabulary: CapabilityVocabulary = field(
        default_factory=shipped_capability_vocabulary
    )
    """What step requirements and capability overrides are checked against (CAP-5)."""

    def serialise(self, item_id: ItemId, content: AnyItemContent) -> bytes:
        """The canonical file of `content` for item `item_id`, within the limits."""
        if isinstance(content, OntologyModuleContent | ShapesContent):
            return self.rdf.serialise(item_id, content).content
        if isinstance(
            content, CompetencyQuestionContent | FewShotExampleContent | DerivationRuleContent
        ):
            if isinstance(content, CompetencyQuestionContent):
                file_content = serialise_competency_question(item_id, content)
            elif isinstance(content, DerivationRuleContent):
                file_content = serialise_derivation_rule(item_id, content)
            else:
                file_content = serialise_few_shot_example(item_id, content, self.rdf)
            maximum = self.rdf.limits.maximum_item_bytes
            if len(file_content) > maximum:
                message = f"An item may have at most {maximum} bytes."
                raise DmwError(
                    ErrorCode.CONTENT_LIMIT_EXCEEDED,
                    message,
                    details={"setting": "content.maximum_item_bytes"},
                )
            return file_content
        return serialise_definition(item_id, content, self.definition_limits)

    def version_of(
        self,
        item_id: ItemId,
        content: AnyItemContent,
        blob_id_of: Callable[[bytes], GitObjectId],
    ) -> VersionRef:
        """The version `content` gets as item `item_id`, before it is stored: blob IDs follow
        from the canonical file alone (D-2, D-4), so a definition can pin an item the same
        commit writes (reviews.md R-8)."""
        return VersionRef(item_id=item_id, version=blob_id_of(self.serialise(item_id, content)))

    def item_version(self, reference: VersionRef, content: bytes) -> ProjectItemVersion:
        """The file as the version `reference` names; `STORED_CONTENT_INVALID` if it is no
        item file or belongs to another item."""
        if is_definition_file(content):
            definition = parse_definition(content)
            _require_same_item(definition.item_id, reference)
            return ProcessItemVersion(reference=reference, content=definition.content)
        if is_few_shot_example_file(content):
            stored_example = parse_few_shot_example(content)
            _require_same_item(stored_example.item_id, reference)
            return FewShotExampleVersion(reference=reference, content=stored_example.content)
        if is_derivation_rule_file(content):
            stored_rule = parse_derivation_rule(content)
            _require_same_item(stored_rule.item_id, reference)
            return DerivationRuleVersion(reference=reference, content=stored_rule.content)
        if content.startswith(_JSON_OBJECT_START):
            stored_question = parse_competency_question(content)
            _require_same_item(stored_question.item_id, reference)
            return CompetencyQuestionVersion(reference=reference, content=stored_question.content)
        stored = self.rdf.parse(content)
        _require_same_item(stored.header.item_id, reference)
        return RdfItemVersion(
            reference=reference,
            kind=stored.header.kind,
            name=stored.header.name,
            inference=stored.header.inference,
            turtle=content.decode(),
            triple_count=len(stored.graph.triples),
        )


@dataclass(frozen=True, slots=True)
class ItemFile:
    """An item file read back as an edit could create it: the item ID its header declares
    and its content."""

    item_id: ItemId
    content: AnyItemContent


def read_item_file(content: bytes) -> ItemFile:
    """Any item kind's stored file as its ID and content, without limits or graph parsing:
    an RDF item keeps its Turtle as written, and storing it makes it canonical.
    `STORED_CONTENT_INVALID` if it is no item file."""
    if is_definition_file(content):
        definition = parse_definition(content)
        return ItemFile(item_id=definition.item_id, content=definition.content)
    if is_few_shot_example_file(content):
        example = parse_few_shot_example(content)
        return ItemFile(item_id=example.item_id, content=example.content)
    if is_derivation_rule_file(content):
        rule = parse_derivation_rule(content)
        return ItemFile(item_id=rule.item_id, content=rule.content)
    if content.startswith(_JSON_OBJECT_START):
        question = parse_competency_question(content)
        return ItemFile(item_id=question.item_id, content=question.content)
    header = read_rdf_item_header(content)
    turtle = content.decode()
    if header.kind is ProjectItemKind.SHAPES:
        shapes = ShapesContent(
            kind="shapes",
            name=header.name,
            turtle=turtle,
            inference=header.inference or InferenceMode.NONE,
            graph=header.graph or CheckedGraph.MODEL,
            recorded_shapes=header.recorded_shapes,
        )
        return ItemFile(item_id=header.item_id, content=shapes)
    module = OntologyModuleContent(
        kind="ontology_module",
        name=header.name,
        turtle=turtle,
        graph=header.graph or CheckedGraph.MODEL,
    )
    return ItemFile(item_id=header.item_id, content=module)


def display_name(kind: ProjectItemKind, content: bytes, language: str | None) -> str:  # noqa: PLR0911 - one case per format
    """An item's name for listings, read as cheaply as its format allows, as its item page names
    it (`ItemVersionBody`): a Workflow's, step's, tool's or label list's in `language` where it
    has one (processes.md P-21; `None` for its own words), a skill's by its title, never by the
    key an agent calls it by."""
    if kind is ProjectItemKind.COMPETENCY_QUESTION:
        return parse_competency_question(content).content.question
    if kind is ProjectItemKind.FEW_SHOT_EXAMPLE:
        return parse_few_shot_example(content).content.name
    if kind is ProjectItemKind.DERIVATION_RULE:
        return parse_derivation_rule(content).content.name
    if kind.is_process_definition:
        definition = parse_definition(content).content
        if isinstance(definition, (WorkflowContent, StepContent, ToolContent, LabelListContent)):
            return translated_name(definition.name, definition.translations, language)
        if isinstance(definition, SkillContent):
            return definition.title
        return definition.name
    return read_rdf_item_header(content).name


def _require_same_item(stored_item_id: ItemId, reference: VersionRef) -> None:
    if stored_item_id != reference.item_id:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID, "The blob holds another item than the reference."
        )
