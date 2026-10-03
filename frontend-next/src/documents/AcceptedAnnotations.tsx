import type { components } from "../api/schema.generated";
import AnnotationTextEditor from "../annotation/AnnotationTextEditor";
import { codePointToCodeUnit } from "../annotation/annotationOffsets";
import type { DocumentRef } from "../sources/references";
import { useDocument } from "./useDocument";

type AnnotationEntity = components["schemas"]["AnnotationEntity"];
type AnnotationDraft = components["schemas"]["AnnotationDraft"];

function isEntity(value: unknown): value is AnnotationEntity {
  return Boolean(value && typeof value === "object" && "type" in value && "value" in value &&
    typeof value.type === "string" && typeof value.value === "string" &&
    (!("start" in value) || value.start == null || Number.isInteger(value.start)) &&
    (!("end" in value) || value.end == null || Number.isInteger(value.end)));
}

function isAnnotationDraft(value: unknown): value is AnnotationDraft {
  return Boolean(value && typeof value === "object" && "header" in value && "subentries" in value &&
    Array.isArray(value.header) && value.header.every(isEntity) && Array.isArray(value.subentries) &&
    value.subentries.every(section => Array.isArray(section) && section.every(isEntity)));
}

export default function AcceptedAnnotations({ reference, branch, payload, vocabulary }: {
  reference: DocumentRef; branch: string; payload: unknown; vocabulary?: components["schemas"]["CorpusVocabulary"];
}) {
  const source = useDocument(reference, branch);
  if (!isAnnotationDraft(payload)) return <p role="alert">The annotation payload cannot be displayed.</p>;
  if (source.isPending) return <p role="status">Loading exact annotation source…</p>;
  if (source.error) return <p role="alert">{source.error.message}</p>;
  const sections = source.data?.source.revision.sections ?? [];
  const annotations = [payload.header, ...payload.subentries];
  if (sections.length !== annotations.length)
    return <p role="alert">Annotation sections do not match the recorded source.</p>;
  return <div className="space-y-3">{sections.map((text, index) => <AnnotationSection key={index}
    title={`${index === 0 ? vocabulary?.sections?.first ?? "Segment" : vocabulary?.sections?.following ?? "Segment"} ${index + 1}`}
    text={text} entities={annotations[index]} />)}</div>;
}

function AnnotationSection({ text, entities, title }: {
  text: string; entities: AnnotationEntity[]; title: string;
}) {
  const placed = entities.flatMap((entity, index) => {
    if (entity.start == null || entity.end == null) return [];
    const start = codePointToCodeUnit(text, entity.start);
    const end = codePointToCodeUnit(text, entity.end);
    if (start == null || end == null || end <= start || text.slice(start, end) !== entity.value) return [];
    return [{ ...entity, id: String(index), start, end }];
  });
  const placedIds = new Set(placed.map(entity => entity.id));
  const unplaced = entities.filter((_entity, index) => !placedIds.has(String(index)));
  return <section>
    <AnnotationTextEditor title={title} text={text} entities={placed} editable={false}
      selectLabel="Select label" addLabel="Add annotation" deleteLabel="Delete annotation" />
    {unplaced.length > 0 && <div role="status"><p>Annotations without an exact displayable span:</p>
      <ul>{unplaced.map((entity, index) => <li key={index}>{entity.type}: {entity.value}</li>)}</ul>
    </div>}
  </section>;
}
