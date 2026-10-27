import { listSourceDocuments, type SourceDocumentListPage } from "../../../../api/content/sourcesApi";
import type { CollectionVersionRef } from "../../../../shared/references/contentReferences";

/** One bounded server page; exact keys and titles use the corpus entry index. */
export function searchEntries(corpusVersion: CollectionVersionRef, query: string, signal: AbortSignal, offset = 0): Promise<SourceDocumentListPage> {
  return listSourceDocuments({ corpusVersion, query: query.trim(), offset, limit: 30 }, signal);
}
