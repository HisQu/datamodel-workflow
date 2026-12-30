"""Runs `builtin:select_ontology_slice@1`: reads the turn's inputs as the slice's evidence and
asks module B for the slice at the turn's bound model version (content D-19). It gives the
slice as a prompt reads it, and its terms as cards, so the Data model view can browse
exactly them (F95)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import ValueKind
from dmw.content.public.project import (
    AnnotationEvidence,
    ExampleEvidence,
    FewShotExampleVersion,
    SliceRequest,
    TextUnit,
)
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.preparation.step_catalogue.ontology_slice_catalogue import (
    ANNOTATIONS_INPUT,
    EXAMPLES_INPUT,
    EXPANDED_INPUT,
    SLICE_OUTPUT,
    TERMS_OUTPUT,
    TEXT_INPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.services import ProjectReads
    from dmw.kernel.ids import ProjectId
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload


async def ontology_slice_outputs(
    content: ContentModule, request: ToolTurnRequestedPayload, *, project_id: ProjectId
) -> dict[str, ToolValue]:
    version = CollectionVersionRef.parse(request.versions_used.content_version)
    reads = content.reads_for(project_id)
    inputs = {name: value.value for name, value in request.run.inputs.items()}
    units = [
        TextUnit(text=str(unit.get("text", "")), segment=str(unit.get("unit")), expanded=expanded)
        for name, expanded in ((TEXT_INPUT, False), (EXPANDED_INPUT, True))
        for unit in _objects(inputs.get(name))
    ]
    slice_request = SliceRequest(
        units=tuple(unit for unit in units if unit.text.strip()),
        annotations=await _annotations(content, reads, inputs.get(ANNOTATIONS_INPUT)),
        similar_examples=await _examples(content, reads, version, inputs.get(EXAMPLES_INPUT)),
    )
    triggers = await content.term_alignments.trigger_properties(version)
    entry = await content.ontology.select_slice(version, slice_request, triggers)
    cards: JsonValue = list(
        (
            await content.ontology.term_cards(
                version, entry.selected.iris(), annotation_properties=()
            )
        ).cards
    )
    return {
        SLICE_OUTPUT: ToolValue(
            kind=ValueKind.TEXT, value=entry.text, digest=tool_value_digest(entry.text)
        ),
        TERMS_OUTPUT: ToolValue(
            kind=ValueKind.TERM_CARDS, value=cards, digest=tool_value_digest(cards)
        ),
    }


async def _annotations(
    content: ContentModule, reads: ProjectReads, value: JsonValue
) -> tuple[AnnotationEvidence, ...]:
    """Each annotation once per term its label stands for (`Label.ontology_terms`), or once
    without a term when the label stands for none; the label list is read as one of the
    project's (`ProjectReads.item`)."""
    if not isinstance(value, dict):
        return ()
    terms: dict[str, tuple[str, ...]] = {}
    label_list = value.get("label_list")
    if isinstance(label_list, str):
        reference = VersionRef.parse(label_list)
        await reads.item(reference)
        listed = await content.process_items.open_label_list(reference)
        terms = {label.key: label.ontology_terms for label in listed.labels}
    evidence: list[AnnotationEvidence] = []
    for annotation in _objects(value.get("annotations")):
        quote, label = str(annotation.get("quote", "")), str(annotation.get("label", ""))
        segment = annotation.get("segment")
        segment_text = segment if isinstance(segment, str) else None
        evidence.extend(
            AnnotationEvidence(quote=quote, label=label, term=term, segment=segment_text)
            for term in terms.get(label) or (None,)
        )
    return tuple(evidence)


async def _examples(
    content: ContentModule, reads: ProjectReads, version: CollectionVersionRef, value: JsonValue
) -> tuple[ExampleEvidence, ...]:
    """The terms each hit's example uses, one entry per hit, so a repeated one counts each
    time; its version is read once, as one of the project's (`ProjectReads.item`)."""
    uses: dict[str, frozenset[str] | None] = {}
    evidence: list[ExampleEvidence] = []
    for hit in _objects(value):
        reference = hit.get("ref")
        if not isinstance(reference, str):
            continue
        if reference not in uses:
            opened = await reads.item(VersionRef.parse(reference))
            uses[reference] = (
                frozenset(await content.ontology.terms_in(version, opened.content.output_turtle))
                if isinstance(opened, FewShotExampleVersion)
                else None
            )
        used = uses[reference]
        if used is not None:
            evidence.append(ExampleEvidence(reference=reference, terms=used))
    return tuple(evidence)


def _objects(value: JsonValue) -> list[dict[str, JsonValue]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []
