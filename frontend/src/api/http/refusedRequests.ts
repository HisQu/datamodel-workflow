import type { UiError } from "../../errors/uiError";

/**
 * What the HTTP client, and the live connection (`features/threads/live`), tell the window of every failed answer to a
 * signed-in session's request, before the caller sees it: so what a caller drops, joins with other reads or no longer waits for is told all the same. It decides nothing;
 * the window does (`projects/reachQuestion`). As with a session's end (`sessionCredentials`), one listener at a time.
 */
export interface RefusedRequest {
  readonly error: UiError;
  /** What the request was, where its answer itself says which projects the person can open; `null` for any other. */
  readonly decidesReach: ReachRead | null;
}

/**
 * What the live connection tells when the server closed it because something the window follows is no longer the
 * person's to read: it names neither the project nor the Run. A refusal it does name is told as a request's is.
 */
export const LIVE_ACCESS_LOST = "liveAccessLost";
export type Refusal = RefusedRequest | typeof LIVE_ACCESS_LOST;

/** The two reads whose answers say which projects the person can open: the list of them, and one project's overview. */
export type ReachRead = "projectList" | "projectOverview";

let listener: ((refused: Refusal) => void) | null = null;

/** Listens until the returned function is called. */
export function listenForRefusedRequests(listen: (refused: Refusal) => void): () => void {
  listener = listen;
  return () => {
    if (listener === listen) listener = null;
  };
}

export function reportRefusedRequest(refused: Refusal): void {
  listener?.(refused);
}
