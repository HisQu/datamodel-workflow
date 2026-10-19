import { rejectUntilAvailable } from "../errors/uiError";
import type { DocumentVersionRef } from "../shared/references/contentReferences";

/**
 * Annotations of a document version: outputs of annotation steps (FR-MODEL-7).
 *
 * Arrives in milestone M3 with Threads. Until then it rejects with `featureUnavailable`.
 */

/** One annotated span. `start` and `end` are character offsets into the segment text. */
export interface AnnotatedSpan {
  readonly type: string;
  readonly value: string;
  readonly start: number;
  readonly end: number;
}

export interface DocumentAnnotations {
  readonly document: DocumentVersionRef;
  readonly spansBySegmentPath: Readonly<Record<string, readonly AnnotatedSpan[]>>;
}

export function readDocumentAnnotations(
  _document: DocumentVersionRef,
  _signal?: AbortSignal,
): Promise<DocumentAnnotations> {
  return rejectUntilAvailable("annotations");
}
