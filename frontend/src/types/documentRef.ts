import type { components } from "../threads/api.generated";

/** One exact source revision, scoped to its project and corpus. */
export type DocumentRef = components["schemas"]["DocumentRef"];

export function sameDocumentRef(left: DocumentRef, right: DocumentRef): boolean {
  return left.project_id === right.project_id && left.corpus_id === right.corpus_id &&
    left.document_id === right.document_id && left.revision === right.revision &&
    left.text_sha256 === right.text_sha256;
}

export function briefDocumentRevision(revision: string): string {
  return revision.length > 12 ? `…${revision.slice(-8)}` : revision;
}
