import type { AnnotationEntity } from "../threads/types";
import { DownloadFormat, formatBodyForDownload } from "./download";

export type ExportAnnotationEntity = AnnotationEntity;

export function serializeAnnotationEntity(entity: ExportAnnotationEntity): ExportAnnotationEntity {
  const serialized: ExportAnnotationEntity = { type: entity.type, value: entity.value };
  if (typeof entity.start === "number" && typeof entity.end === "number") {
    serialized.start = entity.start;
    serialized.end = entity.end;
  }
  return serialized;
}

export interface LegacyAnnotationDownloadPayload {
  regest_id: string;
  annotation_version: string;
  guideline_version: string | null;
  guideline_version_unverified: boolean;
  header_text?: string;
  subentry_texts?: Record<string, string>;
  header_entities: ExportAnnotationEntity[];
  subentry_entities: Array<ExportAnnotationEntity & { subentry_index: number }>;
}

export interface AnnotationDownloadDisplay {
  title: string;
  sourceLine: string;
  metadataLines: string[];
  headerTitle: string;
  subentryTitle: string;
  noHeaderEntities: string;
  noSubentryEntities: string;
  spanLabel: string;
  headerEntities: ExportAnnotationEntity[];
  subentryEntities: ExportAnnotationEntity[];
}

function entityLines(entities: ExportAnnotationEntity[], spanLabel: string): string[] {
  return entities.map((entity, index) => {
    const span = typeof entity.start === "number" && typeof entity.end === "number"
      ? ` [${spanLabel}: ${entity.start}-${entity.end}]` : "";
    return `${index + 1}. ${entity.type}: ${entity.value}${span}`;
  });
}

export function formatAnnotationDownload(
  jsonPayload: unknown, display: AnnotationDownloadDisplay, format: DownloadFormat,
): string {
  if (format === "json") return formatBodyForDownload(jsonPayload, format);
  const headerLines = entityLines(display.headerEntities, display.spanLabel);
  const subentryLines = entityLines(display.subentryEntities, display.spanLabel);
  if (format === "md") return [
    `# ${display.title}`,
    `- ${display.sourceLine}`,
    ...display.metadataLines.map(line => `- ${line}`),
    "",
    `## ${display.headerTitle}`,
    ...(headerLines.length ? headerLines : [`_${display.noHeaderEntities}_`]),
    "",
    `## ${display.subentryTitle}`,
    ...(subentryLines.length ? subentryLines : [`_${display.noSubentryEntities}_`]),
  ].join("\n");
  return [
    display.title,
    display.sourceLine,
    ...display.metadataLines,
    "",
    display.headerTitle,
    ...(headerLines.length ? headerLines : [`- ${display.noHeaderEntities}`]),
    "",
    display.subentryTitle,
    ...(subentryLines.length ? subentryLines : [`- ${display.noSubentryEntities}`]),
  ].join("\n");
}
