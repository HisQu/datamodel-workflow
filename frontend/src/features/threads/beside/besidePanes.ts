/**
 * "Open beside" (UX review §4.4, UX-26): a second pane next to the main one, as view state
 * in the query string. A Thread page opens its subject document or the ontology beside it;
 * a document page opens a Thread beside it.
 */
export const BESIDE_QUERY_KEY = "beside";
/** The Thread shown beside a document: `?beside=thread&thread=<id>`. */
export const BESIDE_THREAD_QUERY_KEY = "thread";

export type ThreadPageBeside = "source" | "ontology";

export const BESIDE_SOURCE_QUERY = `${BESIDE_QUERY_KEY}=source`;

export function threadPageBeside(query: URLSearchParams): ThreadPageBeside | null {
  const value = query.get(BESIDE_QUERY_KEY);
  return value === "source" || value === "ontology" ? value : null;
}

/** The query with `beside` set to `pane`, or removed for `null`; other parameters stay. */
export function withThreadPageBeside(query: URLSearchParams, pane: ThreadPageBeside | null): URLSearchParams {
  const next = new URLSearchParams(query);
  if (pane === null) {
    next.delete(BESIDE_QUERY_KEY);
  } else {
    next.set(BESIDE_QUERY_KEY, pane);
  }
  return next;
}
