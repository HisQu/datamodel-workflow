import React from "react";
import AnnotationTextEditor from "../components/ner/AnnotationTextEditor";
import { createAnnotationLabelOptions } from "../constants/annotationLabels";
import { codepointToUtf16, utf16ToCodepoint } from "../threads/offsets";
import { objectPayload } from "./contracts";
import type { Schema } from "./contracts";

export { codepointToUtf16 as utf16Offset, utf16ToCodepoint as codepointOffset } from "../threads/offsets";

type Draft = Schema["AnnotationDraft"];
type Source = Schema["SourceDocument"];

export function annotationDraft(value: unknown): Draft | undefined {
  if (!objectPayload(value) || !Array.isArray(value.header) || !Array.isArray(value.subentries)) return undefined;
  function entities(candidate: unknown): candidate is Draft["header"] {
    return Array.isArray(candidate) && candidate.every(entity => objectPayload(entity)
      && typeof entity.type === "string" && typeof entity.value === "string"
      && (entity.start == null || typeof entity.start === "number") && (entity.end == null || typeof entity.end === "number"));
  }
  return entities(value.header) && value.subentries.every(entities) ? { header: value.header, subentries: value.subentries } : undefined;
}

export default function AnnotationResult({ draft, source, onChange, onOpenOntologyLabel }: {
  draft: Draft; source: Source; onChange?: (draft: Draft) => void;
  onOpenOntologyLabel?: (label: string) => void;
}) {
  const sections = [{ id: "header", entities: draft.header }, ...draft.subentries.map((entities, index) => ({ id: `subentry-${index + 1}`, entities }))]
    .map(section => {
      const segment = source.segments.find(item => item.segment_id === section.id);
      return { ...section, text: segment ? Array.from(source.text).slice(segment.start, segment.end).join("") : "" };
    });
  const labels = createAnnotationLabelOptions(Array.from(new Set(sections.flatMap(section => section.entities.map(entity => entity.type)))));
  function update(index: number, entities: Draft["header"]) {
    onChange?.(index === 0 ? { ...draft, header: entities } : { ...draft, subentries: draft.subentries.map((group, position) => position === index - 1 ? entities : group) });
  }
  return <section aria-label="Annotations on frozen source">{sections.map((section, sectionIndex) => {
    const spans = section.entities.flatMap((entity, index) => {
      if (typeof entity.start !== "number" || typeof entity.end !== "number" || !Number.isInteger(entity.start)
        || !Number.isInteger(entity.end) || entity.start < 0 || entity.end <= entity.start || entity.end > Array.from(section.text).length) return [];
      const start = codepointToUtf16(section.text, entity.start), end = codepointToUtf16(section.text, entity.end);
      return section.text.slice(start, end) === entity.value ? [{ id: String(index), type: entity.type, value: entity.value, start, end }] : [];
    });
    return <div key={section.id}><AnnotationTextEditor title={section.id} text={section.text} entities={spans}
      editable={!!onChange} labelOptions={labels} selectLabel="Select annotation" addLabel="Add annotation" deleteLabel="Delete annotation"
      onAnnotationLabelClick={onOpenOntologyLabel}
      onAddAnnotation={entity => update(sectionIndex, [...section.entities, { ...entity,
        start: utf16ToCodepoint(section.text, entity.start), end: utf16ToCodepoint(section.text, entity.end) }])}
      onUpdateAnnotationType={(id, type) => update(sectionIndex, section.entities.map((entity, index) => index === Number(id) ? { ...entity, type } : entity))}
      onDeleteAnnotation={id => update(sectionIndex, section.entities.filter((_, index) => index !== Number(id)))} />
      {section.entities.filter((_, index) => !spans.some(span => span.id === String(index))).map((entity, index) => <p key={index}>Unplaced: {onOpenOntologyLabel && !onChange
        ? <button type="button" className="underline" onClick={() => onOpenOntologyLabel(entity.type)}>{entity.type}</button>
        : entity.type} · {entity.value}</p>)}
    </div>;
  })}</section>;
}
