import { ALL_CORPORA, ANY_ATTACHED, searchCorpora, type CorpusSearchHit } from "../../../api/content/searchApi";

/**
 * The document of the project's corpora whose key `written` is, in full or in a short form its
 * corpus declares (TR-B4-03; Johannes: "switch seemless between 10300058 and 3/58"), through the
 * one search, which owns that rule; `null` if no document has that key.
 */
export async function findDocumentByKey(projectId: string, written: string, signal?: AbortSignal): Promise<CorpusSearchHit | null> {
  const result = await searchCorpora(projectId, { query: written, scope: ALL_CORPORA, segmentType: null, attached: ANY_ATTACHED, limit: 1 }, signal);
  const [first] = result.hits;
  return first?.byKey === true ? first : null;
}
