/** One exact source revision, scoped to its project and corpus. */
export interface DocumentRef {
  project_id: string;
  corpus_id: string;
  document_id: string;
  revision: string;
  text_sha256: string;
}
