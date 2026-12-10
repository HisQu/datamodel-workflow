"""The ontology terms of process item versions (V22): the classes a version is (its kind's
and its P-18 types), and the term each value of a format's enum is projected as, one mapping
per enum, which the projection writes, the declaration reader reads back and the
process-model check holds against `dmw-process.ttl`."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.corpus.import_input import ImportMode
from dmw.content.process.artifacts import ANNOTATION_SET_SCHEMA, ArtifactContent, ArtifactMediaType
from dmw.content.process.bindings import BINDINGS_SCHEMA
from dmw.content.process.graph.item_classes import (
    KIND_CLASSES,
    STEP_KIND_CLASSES,
    WORKFLOW_PURPOSE_CLASSES,
)
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.selectors import SelectorKind
from dmw.content.process.steps import AnnotationDestination, SessionMode, StepContent
from dmw.content.process.tools import ModelUse
from dmw.content.process.work_items.boards import WORK_BOARD_SCHEMA
from dmw.content.process.workflows import StepStart, WorkflowContent, WorkflowRole
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.rdf import Iri

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.definition_files import ProcessContent

START_MODES: Final[Mapping[StepStart, Iri]] = {
    StepStart.AUTOMATIC: DMWP.term("AutomaticStart"),
    StepStart.ON_REQUEST: DMWP.term("StartOnRequest"),
}
"""How a workflow step that runs a step definition starts (V22)."""

STEP_ROLES: Final[Mapping[WorkflowRole, Iri]] = {
    WorkflowRole.MAIN: DMWP.term("MainStep"),
    WorkflowRole.INPUT: DMWP.term("InputStep"),
}
"""Whether a workflow step is in the main pipeline or prepares an input (V22)."""

SESSION_MODES: Final[Mapping[SessionMode, Iri]] = {
    SessionMode.THREAD: DMWP.term("ThreadSession"),
    SessionMode.ISOLATED: DMWP.term("IsolatedSession"),
}
"""Which agent session an agent step runs in (W-3); a talk resumes it (F105)."""

RESPONSE_KINDS: Final[Mapping[str, Iri]] = {
    "text": DMWP.term("TextResponse"),
    "choice": DMWP.term("ChoiceResponse"),
    "review_output": DMWP.term("ReviewOutputResponse"),
    "workspace_file": DMWP.term("WorkspaceFileResponse"),
    "review_change_set": DMWP.term("ReviewChangeSetResponse"),
    "decide_results": DMWP.term("DecideResultsResponse"),
    "propose_change": DMWP.term("ProposeChangeResponse"),
    "release_part": DMWP.term("ReleasePartResponse"),
    "keep_memory": DMWP.term("KeepMemoryResponse"),
    "review_memory": DMWP.term("ReviewMemoryResponse"),
}
"""What a person step asks for, by its response's `kind` (W-11)."""

IMPORT_MODES: Final[Mapping[ImportMode, Iri]] = {
    ImportMode.REPLACE_ALL: DMWP.term("ReplaceAllImport"),
    ImportMode.UPSERT: DMWP.term("UpsertImport"),
}
"""How a tool step's corpus import is applied (D-7)."""

ARTIFACT_SCHEMA_CLASSES: Final[Mapping[str, Iri]] = {
    BINDINGS_SCHEMA: DMWP.term("Bindings"),
    ANNOTATION_SET_SCHEMA: DMWP.term("AnnotationSet"),
    WORK_BOARD_SCHEMA: DMWP.term("WorkBoard"),
}
"""The kinds of item version DMW stores as artifacts of one schema: each has a format of its
own, so it is a kind of its own beside `dmwp:CuratedFile` (audit Q03; PG-5, J-XD4)."""

ANNOTATION_DESTINATION_CLASSES: Final[Mapping[AnnotationDestination, Iri]] = {
    # Saved as an artifact of schema dmw-annotation-set/1, a kind of its own (audit Q03).
    AnnotationDestination.CONTENT_CHANGE_SET: DMWP.term("AnnotationSet"),
    AnnotationDestination.KNOWLEDGE_DATA: DMWP.term("ExtractedStatements"),
    AnnotationDestination.THREAD_LOG: DMWP.term("Annotation"),
}
"""What an annotation step proposes, by where its result goes (Q-43, G2)."""


def _named_terms[Value: StrEnum](values: type[Value], suffix: str) -> Mapping[Value, Iri]:
    """The term of each value of a closed list, named after the value: `few_shot_examples`
    is `FewShotExamples<suffix>`, so the enum stays the only list of them."""
    return {
        value: DMWP.term("".join(part.capitalize() for part in value.split("_")) + suffix)
        for value in values
    }


SELECTOR_KINDS: Final = _named_terms(SelectorKind, "Selector")
"""What a selector reads (W-4), as `dmwp:hasSelectorKind` states it."""

MODEL_USES: Final = _named_terms(ModelUse, "ModelUse")
"""What kind of AI model a tool calls itself (PCQ-7), as `dmwp:hasModelUse` states it."""

MEDIA_TYPES: Final[Mapping[ArtifactMediaType, Iri]] = {
    media_type: Iri(f"https://www.iana.org/assignments/media-types/{media_type.value}")
    for media_type in ArtifactMediaType
}
"""An artifact's media type, IANA's own term (`dcterms:format`)."""


def version_class(content: ProcessContent) -> Iri:
    match content:
        case StepContent(definition=definition):
            return STEP_KIND_CLASSES[definition.kind]
        case ArtifactContent(schema_name=schema) if schema in ARTIFACT_SCHEMA_CLASSES:
            return ARTIFACT_SCHEMA_CLASSES[schema]
        case WorkflowContent(purpose=purpose) if purpose is not None:
            return WORKFLOW_PURPOSE_CLASSES[purpose]
        case _:
            return KIND_CLASSES[content.item_kind]


def item_kind_class(content: ProcessContent) -> Iri:
    """The class every version of the item is, which bounds the item as their class (audit
    F22): its kind's class. Not a step's or a Workflow's narrower class, which a later
    version may change. An artifact's versions share no class below `dmwp:ItemVersion`: a
    version's schema may differ from another's, and an artifact may be `kind_of` one of
    another schema, while a curated file and bindings are disjoint (audit Q03, review R3-1)."""
    if isinstance(content, ArtifactContent):
        return DMWP.term("ItemVersion")
    return KIND_CLASSES[content.item_kind]


def stored_kind_classes(kind: ProjectItemKind) -> tuple[Iri, ...]:
    """Every class a version stored as the kind may be: its kind's class, and for an
    artifact each schema's kind of its own (`ARTIFACT_SCHEMA_CLASSES`). What a picker, a
    change set's `holds` or a proposal of the kind reads (review R3-2)."""
    if kind is ProjectItemKind.ARTIFACT:
        return (KIND_CLASSES[kind], *ARTIFACT_SCHEMA_CLASSES.values())
    return (KIND_CLASSES[kind],)


def version_classes(content: ProcessContent) -> tuple[str, ...]:
    """The classes an item version is, besides `dmwp:ItemVersion`: its kind's (a step's
    kind's) and its P-18 `types` (ADR-0032 D1, D7)."""
    return (version_class(content).value, *project_types(content))


def project_types(content: ProcessContent) -> tuple[str, ...]:
    """The classes of the project's vocabulary the item is (processes.md P-18)."""
    match content:
        case StepContent(definition=definition):
            return definition.types or ()
        case WorkflowContent():
            return content.types or ()
        case _:
            return ()
