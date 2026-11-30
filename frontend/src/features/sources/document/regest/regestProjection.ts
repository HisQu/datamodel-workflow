import type { SourceDocument } from "../../../../api/content/sourcesApi";
import { partitionDisplaySources } from "../../../../api/content/documentSegments";
import type { RecordedRegest } from "../../../../api/knowledgeData/regestApi";
import { segmentDisplayName } from "../../../../shared/formatting/segmentNames";

/**
 * The text a recorded regest's graph carries, as display parts with document-wide offsets, and
 * each part's name from the graph's own part facts, and the document segment each part is, where
 * the server names one (#104); the graph keys stay internal. What the
 * statements on it are is the shared view's (`TextWithStatements`).
 */
export function regestDocument(input: RecordedRegest, document: Pick<SourceDocument, "ref" | "metadata">, nameSegment: (segmentPath: string) => string = segmentDisplayName) {
  const parts = partitionDisplaySources(input.sources.map((source) => ({ segmentPath: source.key, segmentType: "", text: source.text, start: source.start ?? 0, end: source.end ?? Array.from(source.text).length, parents: source.parents })));
  const names = new Map(input.sources.flatMap((source) => source.kind == null ? [] : [[source.key, nameSegment(`${source.kind}${source.ordinal == null ? "" : ` ${String(source.ordinal)}`}`)] as const]));
  const fullText = input.sources.find((source) => source.parents.length === 0)?.text ?? parts[0]?.text ?? "";
  const paths = new Map(input.sources.flatMap((source) => (source.segment_path == null ? [] : [[source.key, source.segment_path] as const])));
  return { document: { ...document, fullText, segments: parts }, names, paths };
}
