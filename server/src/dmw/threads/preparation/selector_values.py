"""Selectors rendered as values for tool inputs (processes.md P-6 step 1).

Each selector version that has a value rendering (`SELECTOR_VALUE_KINDS`) reads what it
names at the Thread's exact bindings, like its text rendering, and gives a value of its
kind with every reference it read:

- `subject_text@1` → `text_units`: the subject, or each of its segments of the scope's
  type, as one unit whose `unit` is its reference.
- `label_list@1` and `item@1` → `item`: `{ref, kind, content}`.
- `ontology_terms@2` → `term_cards`, with the annotation properties the selector names;
  `@3` adds those of the `dmw-term-properties/1` artifact it names, at the bindings.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content import (
    TERM_PROPERTIES_SCHEMA,
    ItemValueSelector,
    LabelListSelector,
    OntologyTermsSelector,
    ProjectItemKind,
    SegmentTypeScope,
    SelectorKind,
    SubjectTextSelector,
    TermProperties,
    ValueKind,
    artifact_content_as,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentPath, SegmentRef
from dmw.threads.preparation.catalogue import SELECTOR_VALUE_KINDS
from dmw.threads.preparation.rendering import filtered_terms

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule, Segment, Selector
    from dmw.kernel.refs import SegmentStep
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.preparation.selector_reads import Subject


@dataclass(frozen=True, slots=True)
class RenderedValue:
    kind: ValueKind
    value: JsonValue
    references_read: tuple[str, ...]


@final
class SelectorValueReader:
    __slots__ = ("_content",)

    def __init__(self, content: ContentModule) -> None:
        self._content = content

    async def render(
        self, selector: Selector, bindings: ThreadBindings, subject: Subject | None
    ) -> RenderedValue:
        kind = SELECTOR_VALUE_KINDS.get((SelectorKind(selector.kind), selector.version))
        if kind is None:
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                f"Selector '{selector.kind}' version {selector.version} renders no value.",
                details={"selector_kind": selector.kind, "selector_version": selector.version},
            )
        version = CollectionVersionRef.parse(bindings.content_version)
        match selector:
            case SubjectTextSelector():
                return _text_units(selector, subject)
            case LabelListSelector():
                item = await self._content.process_items.item_value(version, selector.label_list)
                if item.kind is not ProjectItemKind.LABEL_LIST:
                    raise _wrong_item(ProjectItemKind.LABEL_LIST)
                return RenderedValue(kind, item.model_dump(mode="json"), (str(item.ref),))
            case ItemValueSelector():
                item = await self._content.process_items.item_value(version, selector.item)
                return RenderedValue(kind, item.model_dump(mode="json"), (str(item.ref),))
            case OntologyTermsSelector():
                return await self._term_cards(version, selector, subject)
            case _:
                raise DmwError(ErrorCode.DEFINITION_INVALID, "This selector renders no value.")

    async def _term_cards(
        self,
        version: CollectionVersionRef,
        selector: OntologyTermsSelector,
        subject: Subject | None,
    ) -> RenderedValue:
        process_items = self._content.process_items
        modules = [
            (
                await process_items.resolve_item(version, module, ProjectItemKind.ONTOLOGY_MODULE)
            ).item_id
            for module in selector.modules
        ]
        listing = await self._content.ontology.terms(
            version, term_kinds=frozenset(selector.term_kinds), modules=modules or None
        )
        terms = filtered_terms(
            listing.terms, selector.filter, subject.text if subject is not None else None
        )
        properties, properties_read = await self._annotation_properties(version, selector)
        cards = await self._content.ontology.term_cards_of_terms(
            version, terms, annotation_properties=properties, modules=modules or None
        )
        references = (
            str(version),
            *(str(module.reference) for module in listing.modules),
            *properties_read,
        )
        return RenderedValue(ValueKind.TERM_CARDS, list(cards), references)

    async def _annotation_properties(
        self, version: CollectionVersionRef, selector: OntologyTermsSelector
    ) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """The selector's own annotation properties, then those of the artifact it names;
        and the artifact version read, if any."""
        if selector.annotation_properties_from is None:
            return selector.annotation_properties, ()
        process_items = self._content.process_items
        reference = await process_items.resolve_item(
            version, selector.annotation_properties_from, ProjectItemKind.ARTIFACT
        )
        bound = artifact_content_as(
            await process_items.open_artifact(reference), TERM_PROPERTIES_SCHEMA, TermProperties
        )
        return (*selector.annotation_properties, *bound.properties), (str(reference),)


def _text_units(selector: SubjectTextSelector, subject: Subject | None) -> RenderedValue:
    if subject is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The step reads the Thread's subject, but the Thread binds none.",
            details={"resource_kind": "subject"},
        )
    if isinstance(selector.scope, SegmentTypeScope):
        found = _segments_of_type(subject.segment, subject.path, selector.scope.segment_type)
        units = [
            _unit(
                str(
                    SegmentRef(document=subject.document_reference, segment_path=SegmentPath(path))
                ),
                subject.document.text_of(segment),
            )
            for segment, path in found
        ]
    else:
        units = [_unit(subject.reference, subject.text)]
    return RenderedValue(ValueKind.TEXT_UNITS, units, (subject.reference,))


def _segments_of_type(
    segment: Segment, path: tuple[SegmentStep, ...], segment_type: str
) -> list[tuple[Segment, tuple[SegmentStep, ...]]]:
    found: list[tuple[Segment, tuple[SegmentStep, ...]]] = []
    if path and segment.segment_type == segment_type:
        found.append((segment, path))
    for child in segment.children:
        child_path = (*path, child.step)
        if child.segment_type == segment_type:
            found.append((child, child_path))
        found.extend(_segments_of_type(child, child_path, segment_type))
    return found


def _unit(reference: str, text: str) -> JsonValue:
    return {
        "unit": reference,
        "text": text,
        "text_sha256": f"sha256:{hashlib.sha256(text.encode()).hexdigest()}",
        "source_map": [],
    }


def _wrong_item(kind: ProjectItemKind) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        f"The selector names no {kind.value.replace('_', ' ')}.",
        details={"resource_kind": "item", "item_kind": kind.value},
    )
