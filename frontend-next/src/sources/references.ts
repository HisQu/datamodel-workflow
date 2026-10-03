import type { components } from "../api/schema.generated";

export type DocumentRef = components["schemas"]["DocumentRef"];
export type DocumentIdentity = Pick<DocumentRef, "corpus_id" | "document_id"> &
  Partial<Pick<DocumentRef, "project_id" | "revision" | "text_sha256">>;

export function sameDocument(a: DocumentRef, b: DocumentRef): boolean {
  return a.project_id === b.project_id && a.corpus_id === b.corpus_id &&
    a.document_id === b.document_id && a.revision === b.revision &&
    a.text_sha256 === b.text_sha256;
}

export function referenceKey(reference: DocumentIdentity): string {
  return JSON.stringify([reference.project_id, reference.corpus_id, reference.document_id,
    reference.revision, reference.text_sha256]);
}
