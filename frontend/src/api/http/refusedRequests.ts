import type { UiError } from "../../errors/uiError";

/**
 * What the HTTP client tells the window of every failed answer to a signed-in session's request, before the caller sees
 * it: so what a caller drops, joins with other reads or no longer waits for is told all the same. It decides nothing;
 * the window does (`projects/reachQuestion`). As with a session's end (`sessionCredentials`), one listener at a time.
 */
export interface RefusedRequest {
  readonly error: UiError;
  /** What the request was, where its answer itself says which projects the person can open; `null` for any other. */
  readonly decidesReach: ReachRead | null;
}

/** The two reads whose answers say which projects the person can open: the list of them, and one project's overview. */
export type ReachRead = "projectList" | "projectOverview";

let listener: ((refused: RefusedRequest) => void) | null = null;

/** Listens until the returned function is called. */
export function listenForRefusedRequests(listen: (refused: RefusedRequest) => void): () => void {
  listener = listen;
  return () => {
    if (listener === listen) listener = null;
  };
}

export function reportRefusedRequest(refused: RefusedRequest): void {
  listener?.(refused);
}
