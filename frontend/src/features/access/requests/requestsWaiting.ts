import { useSyncExternalStore } from "react";
import { listWaitingScopes, type WaitingScope } from "../../../api/access/accessRequestsApi";
import { PolledRead } from "../../../shared/loading/polledRead";

/**
 * Where requests the signed-in person may grant wait (PRV-180; accounts.md GS-8, F133), the one reader of it for
 * the top bar's count of what they decide and the Runs sidebar's card. Requests are not announced live, so it is
 * read as the review inbox is: while shown, every two minutes while the window is visible, when it gets the focus
 * back, and at once after a decision here.
 */
const NONE: readonly WaitingScope[] = [];

/** `null` until the first answer. */
const waiting = new PolledRead<readonly WaitingScope[] | null>({
  read: (signal) => listWaitingScopes(signal),
  initial: null,
  everyMilliseconds: 120_000,
});

/** Read it again now: a request was decided here. */
export function rereadRequestsWaiting(): void {
  waiting.reread();
}

/** The scopes as last read, the one with the oldest request first; none before the first read. */
export function useRequestsWaiting(): readonly WaitingScope[] {
  return useSyncExternalStore(waiting.subscribe, waiting.current) ?? NONE;
}

/** How many requests wait for the person in all. */
export function requestsWaitingCount(scopes: readonly WaitingScope[]): number {
  return scopes.reduce((sum, scope) => sum + scope.waiting, 0);
}

/**
 * How many requests the person may grant wait in the project, or (`projectId` null) at the installation, as last read;
 * `null` before the first answer.
 */
export function useRequestsWaitingIn(projectId: string | null): number | null {
  const scopes = useSyncExternalStore(waiting.subscribe, waiting.current);
  return scopes === null ? null : (scopes.find((scope) => scope.projectId === projectId)?.waiting ?? 0);
}
