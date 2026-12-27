import { useMemo, useSyncExternalStore } from "react";
import { listWaitingScopes, type WaitingScope } from "../../../api/access/accessRequestsApi";
import { refusedSince } from "../../../projects/projectBelief";
import { useProjectList } from "../../../projects/projectContext";
import { numberRead } from "../../../projects/readOrder";
import { PolledRead } from "../../../shared/loading/polledRead";

/**
 * Where requests the signed-in person may grant wait (PRV-180; accounts.md GS-8, F133), the one reader of it for
 * the top bar's count of what they decide and the Runs sidebar's card. Requests are not announced live, so it is
 * read as the review inbox is: while shown, every two minutes while the window is visible, when it gets the focus
 * back, and at once after a decision here. A project the window has learned is refused since leaves at once (WA-15).
 */
const NONE: readonly WaitingScope[] = [];

interface ScopesRead {
  /** The read's number among the window's (`readOrder`). */
  readonly sentAt: number;
  readonly scopes: readonly WaitingScope[];
}

/** `null` until the first answer. */
const waiting = new PolledRead<ScopesRead | null>({
  read: async (signal) => ({ sentAt: numberRead(), scopes: await listWaitingScopes(signal) }),
  initial: null,
  everyMilliseconds: 120_000,
});

/** Read it again now: a request was decided here. */
export function rereadRequestsWaiting(): void {
  waiting.reread();
}

/**
 * The scopes as last read, without the projects refused since, the one with the oldest request first; none before the
 * first read. The installation is no project, so its scope always stays.
 */
export function useRequestsWaiting(): readonly WaitingScope[] {
  const read = useSyncExternalStore(waiting.subscribe, waiting.current);
  const { believed } = useProjectList();
  return useMemo(
    () =>
      read?.scopes.filter(({ projectId }) => projectId === null || !refusedSince(believed(projectId), read.sentAt)) ??
      NONE,
    [read, believed],
  );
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
  const read = useSyncExternalStore(waiting.subscribe, waiting.current);
  return read === null ? null : (read.scopes.find((scope) => scope.projectId === projectId)?.waiting ?? 0);
}
