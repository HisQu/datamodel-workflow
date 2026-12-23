"""Which view shows a value of a type (ADR-0032 D8, amended 21 Dec 2026): the one rule, and
DMW's views by the class each was built for. Module B decides; the web app renders the view it
is told by name (architecture §4.4). Pure.

A type takes its own view, else its most specific ancestor's, else its base's. The ancestry is
the type model's (`TypeModel.lineage`); this walks no subclass chain of its own. Where several
nearest ancestors with a view tie and none extends another, an explicit preference decides,
else the base's view, never the registry's order.

- `edit`: the field a value is entered in.
- `pick`: the control a value is chosen with.
- `inspect`: how a card shows what fills an input.
- `show`: the viewer an item version's page shows it in (#287).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.graph.vocabulary import DMWP

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.process.datatypes.type_model import TypeLineage


class PresentationOperation(StrEnum):
    EDIT = "edit"
    PICK = "pick"
    INSPECT = "inspect"
    SHOW = "show"


class EditView(StrEnum):
    CHECKBOX = "checkbox"
    INTEGER = "integer"
    NUMBER = "number"
    TEXT = "text"


class PickView(StrEnum):
    LIBRARY = "library"
    LLM_ROUTE = "llm_route"
    RESULT = "result"


class InspectView(StrEnum):
    THREAD_BINDING = "thread_binding"
    ITEM = "item"


class ItemViewer(StrEnum):
    STORED_TEXT = "stored_text"
    """The stored file as text: Turtle or JSON, as the server stores it."""
    MARKDOWN = "markdown"
    """The Markdown a prompt or a skill is written in, its definition on request."""
    TOOL_SCRIPT = "tool_script"
    """A tool's declaration and code."""
    ARTIFACT_CONTENT = "artifact_content"
    """An artifact's content by its media type and schema, with its versions."""
    DATA_MODEL = "data_model"
    """An RDF graph's terms as the Data model page lists them, its Turtle one tab away."""
    QUESTION = "question"
    """A competency question as people read it, its stored file on request."""
    LABEL_LIST = "label_list"
    """A label list's labels in the reader's language, its stored file on request."""


type View = EditView | PickView | InspectView | ItemViewer


class PresentationVia(StrEnum):
    OWN = "own"
    """Built for the type itself."""
    ANCESTOR = "ancestor"
    """A nearer class's."""
    BASE = "base"
    """Its base type's."""


@dataclass(frozen=True, slots=True)
class Presentation:
    target: str
    """The class the view was built for."""
    operation: PresentationOperation
    view: View


@dataclass(frozen=True, slots=True)
class ResolvedPresentation:
    presentation: Presentation
    via: PresentationVia
    tied: tuple[str, ...]
    """The ancestors with a view that tied, ordered by IRI, when the base's view or a preference
    settled it; empty without a tie."""


@dataclass(frozen=True, slots=True)
class TypePresentation:
    """How a value of one type is entered, chosen and shown; `None` where no view applies."""

    type: str
    edit: ResolvedPresentation | None
    pick: ResolvedPresentation | None
    inspect: ResolvedPresentation | None


def _registered(
    operation: PresentationOperation, views: Mapping[str, View]
) -> tuple[Presentation, ...]:
    return tuple(Presentation(target, operation, view) for target, view in views.items())


_ITEM_CLASSES: Final = (
    "ItemVersion",
    "Workflow",
    "StepDefinition",
    "Prompt",
    "Tool",
    "Skill",
    "CuratedFile",
    "Bindings",
    "AnnotationSet",
    "WorkBoard",
    "LabelList",
    "OntologyModule",
    "ShapesGraph",
    "CompetencyQuestion",
    "FewShotExample",
    "CapabilityOverrides",
)
"""A step kind (`AgentStepDefinition` …) takes `StepDefinition`'s view through its lineage."""
_THREAD_BINDINGS: Final = ("CorpusEntry", "Document", "Segment", "Corpus", "SourceVersion")

PRESENTATIONS: Final[tuple[Presentation, ...]] = (
    *_registered(
        PresentationOperation.EDIT,
        {
            BaseType.BOOLEAN.value: EditView.CHECKBOX,
            BaseType.INTEGER.value: EditView.INTEGER,
            BaseType.DECIMAL.value: EditView.NUMBER,
            BaseType.STRING.value: EditView.TEXT,
            # An ontology slice is a kind of thing written as text: entered in the text field (V2).
            DMWP.term("OntologySlice").value: EditView.TEXT,
        },
    ),
    # An agent step's LLM route (`dmwp:runsWith`, F106) is chosen in the LLM picker; a recorded
    # result among those the person may decide (A8).
    *_registered(
        PresentationOperation.PICK,
        {
            DMWP.term("ItemVersion").value: PickView.LIBRARY,
            DMWP.term("LlmRoute").value: PickView.LLM_ROUTE,
            DMWP.term("ResultReference").value: PickView.RESULT,
        },
    ),
    *_registered(
        PresentationOperation.INSPECT,
        {
            **{DMWP.term(name).value: InspectView.THREAD_BINDING for name in _THREAD_BINDINGS},
            **{DMWP.term(name).value: InspectView.ITEM for name in _ITEM_CLASSES},
        },
    ),
    # Every item version has a viewer: its stored text where nothing nearer has one.
    *_registered(
        PresentationOperation.SHOW,
        {
            DMWP.term("ItemVersion").value: ItemViewer.STORED_TEXT,
            **{DMWP.term(name).value: ItemViewer.MARKDOWN for name in ("Prompt", "Skill")},
            DMWP.term("Tool").value: ItemViewer.TOOL_SCRIPT,
            **{
                DMWP.term(name).value: ItemViewer.ARTIFACT_CONTENT
                for name in ("CuratedFile", "Bindings", "AnnotationSet", "WorkBoard")
            },
            **{
                DMWP.term(name).value: ItemViewer.DATA_MODEL
                for name in ("OntologyModule", "ShapesGraph")
            },
            DMWP.term("CompetencyQuestion").value: ItemViewer.QUESTION,
            DMWP.term("LabelList").value: ItemViewer.LABEL_LIST,
        },
    ),
)
"""DMW's views, each registered for the class it was built for and by what it does."""

PRESENTATION_PREFERENCES: Final[Mapping[str, str]] = {}
"""Where a type has several nearest ancestors with a view, none of which extends another: the
class whose view it takes, by type. No type has one yet: an ambiguous one takes its base's."""


def resolve_presentation(
    lineage: TypeLineage,
    operation: PresentationOperation,
    registry: Sequence[Presentation] = PRESENTATIONS,
    preferences: Mapping[str, str] = PRESENTATION_PREFERENCES,
) -> ResolvedPresentation | None:
    """The view that shows `lineage.type` for `operation`; `None` where neither the type, an
    ancestor nor its base has one."""
    views = {entry.target: entry for entry in registry if entry.operation is operation}
    own = views.get(lineage.type)
    if own is not None:
        return ResolvedPresentation(own, PresentationVia.OWN, ())
    candidates = [found for found in lineage.classes if found.iri in views]
    # Drop a candidate another candidate extends: it is less specific.
    nearest = sorted(
        found.iri
        for found in candidates
        if not any(other.iri != found.iri and found.iri in other.extends for other in candidates)
    )
    base = None if lineage.base is None else lineage.base.value
    if len(nearest) == 1:
        (only,) = nearest
        via = PresentationVia.BASE if only == base else PresentationVia.ANCESTOR
        return ResolvedPresentation(views[only], via, ())
    if len(nearest) > 1:
        preferred = preferences.get(lineage.type)
        if preferred in nearest:
            return ResolvedPresentation(views[preferred], PresentationVia.ANCESTOR, tuple(nearest))
        if base is not None and base in views:
            return ResolvedPresentation(views[base], PresentationVia.BASE, tuple(nearest))
    return None


def type_presentation(lineage: TypeLineage) -> TypePresentation:
    """How a value of the lineage's type is entered, chosen and shown."""
    return TypePresentation(
        type=lineage.type,
        edit=resolve_presentation(lineage, PresentationOperation.EDIT),
        pick=resolve_presentation(lineage, PresentationOperation.PICK),
        inspect=resolve_presentation(lineage, PresentationOperation.INSPECT),
    )
