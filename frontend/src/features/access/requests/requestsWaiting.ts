import { useSyncExternalStore } from "react";
import { listWaitingScopes, type WaitingScope } from "../../../api/access/accessRequestsApi";
import { PolledRead } from "../../../shared/loading/polledRead";

/**
 * Where requests the signed-in person may grant wait (PRV-180; accounts.md GS-8, F133), the one reader of it for
 * the top bar's count of what they decide and the Runs sidebar's card. Requests are not announced live, so it is
 * read as the review inbox is: while shown, every two minutes while the window is visible, when it gets the focus
 * back, and at once after a decision here.
 */
const waiting = new PolledRead<readonly WaitingScope[]>({
  read: (signal) => listWaitingScopes(signal),
  initial: [],
  everyMilliseconds: 120_000,
});

/** Read it again now: a request was decided here. */
export function rereadRequestsWaiting(): void {
  waiting.reread();
}

/** The scopes as last read, the one with the oldest request first; none before the first read. */
export function useRequestsWaiting(): readonly WaitingScope[] {
  return useSyncExternalStore(waiting.subscribe, waiting.current);
}

/** How many requests wait for the person in all. */
export function requestsWaitingCount(scopes: readonly WaitingScope[]): number {
  return scopes.reduce((sum, scope) => sum + scope.waiting, 0);
}
