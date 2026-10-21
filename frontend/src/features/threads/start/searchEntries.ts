import { listSourceDocuments, readSourceDocument, type SourceDocumentSummary } from "../../../api/content/sourcesApi";
import type { CollectionVersionRef } from "../../../shared/references/contentReferences";

/** Reuse the Sources listing. Titles live in document metadata, not its listing. */
export async function searchEntries(corpusVersion: CollectionVersionRef, query: string, signal: AbortSignal): Promise<readonly SourceDocumentSummary[]> {
  const needle = query.trim().toLocaleLowerCase();
  const matches: SourceDocumentSummary[] = [];
  let offset = 0;
  while (!signal.aborted) {
    const page = await listSourceDocuments({ corpusVersion, offset, limit: 100 }, signal);
    if (needle === "") return page.documents.slice(0, 30);
    // Bound concurrent document reads; do not load a whole corpus into memory.
    for (let index = 0; index < page.documents.length; index += 8) {
      const results = await Promise.all(page.documents.slice(index, index + 8).map(async (document) => {
        if (document.key.toLocaleLowerCase().includes(needle)) return document;
        const detail = await readSourceDocument(document.ref, signal);
        const title = detail.metadata["title"] ?? "";
        return title.toLocaleLowerCase().includes(needle) ? { ...document, key: `${document.key} - ${title}` } : null;
      }));
      matches.push(...results.filter((result) => result !== null));
      if (matches.length >= 30) return matches.slice(0, 30);
    }
    offset += page.documents.length;
    if (offset >= page.totalDocumentCount || page.documents.length === 0) break;
  }
  return matches;
}
