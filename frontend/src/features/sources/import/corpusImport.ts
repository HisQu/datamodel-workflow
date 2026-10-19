import type { ApiSchema } from "../../../api/apiSchema";
import {
  changeSegmentation,
  createCorpus,
  importJsonLines,
  type CorpusImportResult,
  type CorpusSummary,
  type ImportMode,
  type SegmentationConfigurationInput,
} from "../../../api/content/corporaApi";
import { isJsonObject } from "../../../api/http/jsonDecoding";

/**
 * What one import does, in order: create the corpus or re-segment it if asked, then import
 * the JSON Lines file as a new corpus version. Each step names the version it builds on, so
 * a concurrent change fails with `content_version_conflict` instead of being overwritten.
 */
export type ImportTarget =
  | { readonly kind: "newCorpus"; readonly projectId: string; readonly name: string; readonly segmentation: SegmentationConfigurationInput }
  | { readonly kind: "existingCorpus"; readonly corpus: CorpusSummary; readonly newSegmentation: SegmentationConfigurationInput | null };

export interface CorpusImportOutcome {
  readonly corpusId: string;
  readonly segmentationResult: CorpusImportResult | null;
  readonly documentsResult: CorpusImportResult;
}

export async function runCorpusImport(target: ImportTarget, file: Blob, mode: ImportMode): Promise<CorpusImportOutcome> {
  if (target.kind === "newCorpus") {
    const corpus = await createCorpus(target.projectId, target.name, target.segmentation);
    const documentsResult = await importJsonLines(corpus.corpusId, file, mode, corpus.latestVersion);
    return { corpusId: corpus.corpusId, segmentationResult: null, documentsResult };
  }
  const { corpus, newSegmentation } = target;
  const segmentationResult =
    newSegmentation === null ? null : await changeSegmentation(corpus.corpusId, newSegmentation, corpus.latestVersion);
  const documentsResult = await importJsonLines(
    corpus.corpusId,
    file,
    mode,
    segmentationResult?.version ?? corpus.latestVersion,
  );
  return { corpusId: corpus.corpusId, segmentationResult, documentsResult };
}

/** Read the segmentation text the user typed; `null` if it is not a JSON object. */
export function parseSegmentationText(text: string): SegmentationConfigurationInput | null {
  try {
    const parsed: unknown = JSON.parse(text);
    return isJsonObject(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

/** Starting points for the segmentation (`docs/components/content.md` D-6). */
export const SEGMENTATION_TEMPLATES = {
  /** Each document is one segment. */
  flat: { format: "dmw-segmentation/1", document_segment_type: "document", rules: {} },
  /** A head, then parts that each start with a number such as `1. ` at a line start. */
  headAndNumberedParts: {
    format: "dmw-segmentation/1",
    document_segment_type: "entry",
    rules: {
      entry: {
        boundary_pattern: "(?m)^\\d+\\.\\s",
        leading_segment_type: "head",
        repeated_segment_type: "subentry",
        trim_whitespace: true,
      },
    },
  },
} as const satisfies Record<string, ApiSchema<"SegmentationConfiguration">>;

export type SegmentationTemplateName = keyof typeof SEGMENTATION_TEMPLATES;

export function segmentationTemplateText(name: SegmentationTemplateName): string {
  return JSON.stringify(SEGMENTATION_TEMPLATES[name], null, 2);
}
