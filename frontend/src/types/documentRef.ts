/** One exact source revision, scoped to its project and corpus. */
export interface DocumentRef {
  project_id: string;
  corpus_id: string;
  document_id: string;
  revision: string;
  text_sha256: string;
}

export function sameDocumentRef(left: DocumentRef, right: DocumentRef): boolean {
  return left.project_id === right.project_id && left.corpus_id === right.corpus_id &&
    left.document_id === right.document_id && left.revision === right.revision &&
    left.text_sha256 === right.text_sha256;
}

export function briefDocumentRevision(revision: string): string {
  return revision.length > 12 ? `…${revision.slice(-8)}` : revision;
}
