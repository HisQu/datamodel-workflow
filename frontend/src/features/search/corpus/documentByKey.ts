import { ALL_CORPORA, ANY_ATTACHED, searchCorpora, type CorpusSearchHit } from "../../../api/content/searchApi";
import { isProblemWithCode, toUiError } from "../../../errors/uiError";

/**
 * The document of the project's corpora whose key `written` is, in full or in a short form its
 * corpus declares (TR-B4-03; Johannes: "switch seemless between 10300058 and 3/58"), through the
 * one search, which owns that rule; `null` if no document has that key. The server finds a key
 * whatever its syntax, and refuses a query's syntax only when no document has it as a key, so
 * that refusal is a key miss here (Sol N1: `Letter~1#head` in light mode). A query too long to
 * look up (`maximum_characters`) proves nothing, so it fails (Sol N2).
 */
export async function findDocumentByKey(projectId: string, written: string, signal?: AbortSignal): Promise<CorpusSearchHit | null> {
  try {
    const result = await searchCorpora(projectId, { query: written, scope: ALL_CORPORA, segmentType: null, attached: ANY_ATTACHED, limit: 1 }, signal);
    const [first] = result.hits;
    return first?.byKey === true ? first : null;
  } catch (caught) {
    const error = toUiError(caught);
    const refusesSyntax = isProblemWithCode(error, "invalid_value") && error.kind === "problem"
      && error.problem.details["field"] === "query" && !("maximum_characters" in error.problem.details);
    if (refusesSyntax) return null;
    throw caught;
  }
}
