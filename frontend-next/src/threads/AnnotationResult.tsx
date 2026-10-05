import AnnotationTextEditor from "../annotation/AnnotationTextEditor";
import { createAnnotationLabelOptions } from "../annotation/annotationLabels";
import { annotationSections, codepointOffset, utf16Offset } from "./annotationPayload";
import type { AnnotationDraft, SourceDocument } from "./annotationPayload";
import type { InternalLinkEvent } from '../ui/internalLink';

export default function AnnotationResult({ draft, source, onChange, onSelectLabel }: {
  draft: AnnotationDraft; source: SourceDocument; onChange?: (draft: AnnotationDraft) => void;
  onSelectLabel?: (label: string, event?: InternalLinkEvent) => void;
}) {
  const sections = annotationSections(draft, source);
  function update(sectionIndex: number, entities: AnnotationDraft["header"]) {
    onChange?.(sectionIndex === 0 ? { ...draft, header: entities } : { ...draft, subentries: draft.subentries.map((group, index) => index === sectionIndex - 1 ? entities : group) });
  }
  const labels = createAnnotationLabelOptions([...new Set(sections.flatMap(section => section.entities.map(entity => entity.type)))]);
  return <section aria-label="Annotations on frozen source">{sections.map((section, sectionIndex) => {
    const spans = section.entities.flatMap((entity, index) => {
      if (typeof entity.start !== "number" || typeof entity.end !== "number" || !Number.isInteger(entity.start) || !Number.isInteger(entity.end) || entity.start < 0 || entity.end <= entity.start || entity.end > Array.from(section.text).length) return [];
      const start = utf16Offset(section.text, entity.start);
      const end = utf16Offset(section.text, entity.end);
      return section.text.slice(start, end) === entity.value ? [{ id: String(index), type: entity.type, value: entity.value, start, end }] : [];
    });
    return <div key={section.id}>
      <AnnotationTextEditor title={section.id} text={section.text} entities={spans} editable={Boolean(onChange)} labelOptions={labels}
        selectLabel="Select annotation" addLabel="Add annotation" deleteLabel="Delete annotation"
        onSelectAnnotation={(id, event) => {
          const entity = id === null ? undefined : section.entities[Number(id)];
          if (entity) { if (event) onSelectLabel?.(entity.type, event); else onSelectLabel?.(entity.type); }
        }}
        onAddAnnotation={entity => update(sectionIndex, [...section.entities, { ...entity, start: codepointOffset(section.text, entity.start), end: codepointOffset(section.text, entity.end) }])}
        onUpdateAnnotationType={(id, type) => update(sectionIndex, section.entities.map((entity, index) => index === Number(id) ? { ...entity, type } : entity))}
        onDeleteAnnotation={id => update(sectionIndex, section.entities.filter((_, index) => index !== Number(id)))} />
      {section.entities.filter((_, index) => !spans.some(span => span.id === String(index))).map((entity, index) => <p key={index}>Unplaced: {entity.type} · {entity.value}</p>)}
    </div>;
  })}</section>;
}
