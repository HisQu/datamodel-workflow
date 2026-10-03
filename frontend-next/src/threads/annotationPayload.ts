import type { components } from "../api/schema.generated";
import { jsonObject } from "./threadTypes";

export type AnnotationDraft = components["schemas"]["AnnotationDraft"];
export type SourceDocument = components["schemas"]["SourceDocument"];

export function annotationDraft(value: unknown): AnnotationDraft | undefined {
  if (!jsonObject(value) || !Array.isArray(value.header) || !Array.isArray(value.subentries)) return undefined;
  function entities(value: unknown): value is AnnotationDraft["header"] {
    return Array.isArray(value) && value.every(entity => jsonObject(entity) && typeof entity.type === "string" && typeof entity.value === "string"
      && (entity.start == null || typeof entity.start === "number") && (entity.end == null || typeof entity.end === "number"));
  }
  return entities(value.header) && value.subentries.every(entities) ? { header: value.header, subentries: value.subentries } : undefined;
}

export function utf16Offset(text: string, codepoints: number): number { return Array.from(text).slice(0, codepoints).join("").length; }
export function codepointOffset(text: string, utf16: number): number { return Array.from(text.slice(0, utf16)).length; }

export function annotationSections(draft: AnnotationDraft, source: SourceDocument) {
  return [{ id: "header", entities: draft.header }, ...draft.subentries.map((entities, index) => ({ id: `subentry-${index + 1}`, entities }))]
    .map(section => {
      const segment = source.segments.find(segment => segment.segment_id === section.id);
      return { ...section, text: segment ? Array.from(source.text).slice(segment.start, segment.end).join("") : "" };
    });
}
