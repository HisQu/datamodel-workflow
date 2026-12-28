import { createContext, useCallback, useContext, useEffect, useSyncExternalStore } from "react";
import type { ThreadStateMessage } from "../../../api/threads/liveMessages";
import type { ProjectThreadList } from "../list/projectThreads";
import type { LiveConnectionState } from "./liveConnection";
import type { LiveThreadEntries } from "./liveThread";
import type { ThreadLiveClient } from "./threadLiveClient";
import type { TurnProgressView } from "./turnProgress";

export const ThreadLiveContext = createContext<ThreadLiveClient | null>(null);

export function useThreadLiveClient(): ThreadLiveClient {
  const client = useContext(ThreadLiveContext);
  if (client === null) {
    throw new Error("useThreadLiveClient must be used inside ThreadLiveProvider.");
  }
  return client;
}

/** One slice of the live client: the component renders again only when that slice's value changes (M4 P3). */
function useLiveSlice<T>(read: (client: ThreadLiveClient) => T): T {
  const client = useThreadLiveClient();
  return useSyncExternalStore(
    useCallback((listener) => client.subscribe(listener), [client]),
    () => read(client),
  );
}

/**
 * Follow a Thread while the component is mounted. A page starts with recent entries, the
 * sidebar and the run graph with the last one; a later watcher that wants earlier entries has
 * them read in, and older ones are read on request (`loadEarlier`). `null` waits, for example
 * for the overview.
 */
export function useWatchThread(threadId: string, startAfter: number | null): void {
  const client = useThreadLiveClient();
  useEffect(
    () => (startAfter === null ? undefined : client.watch(threadId, startAfter)),
    [client, threadId, startAfter],
  );
}

/** A watched Thread's log and its delivery; `undefined` while it is not watched. */
export function useLiveEntries(threadId: string): LiveThreadEntries | undefined {
  return useLiveSlice((client) => client.thread(threadId)?.entries);
}

/** A watched Thread's latest `thread_state`: module C's facts of it now. */
export function useLiveRunFacts(threadId: string): ThreadStateMessage | null {
  return useLiveSlice((client) => client.thread(threadId)?.state ?? null);
}

/** One open turn's progress; only its own updates render the reader. */
export function useTurnProgress(threadId: string, turnId: string | null): TurnProgressView | undefined {
  return useLiveSlice((client) => (turnId === null ? undefined : client.thread(threadId)?.progress.get(turnId)));
}

/** Follow a project's Thread list while the component is mounted (Q-62). */
export function useLiveProject(projectId: string, limit: number): ProjectThreadList | undefined {
  const client = useThreadLiveClient();
  useEffect(() => client.watchProject(projectId, limit), [client, projectId, limit]);
  return useLiveSlice((found) => found.project(projectId));
}

/** What `read` takes from a project's Thread list while some view follows it, else from `undefined`; follows none. */
export function useHeldProjectList<T>(projectId: string | null, read: (list: ProjectThreadList | undefined) => T): T {
  return useLiveSlice((client) => read(projectId === null ? undefined : client.project(projectId)));
}

export function useLiveConnectionState(): LiveConnectionState {
  return useLiveSlice((client) => client.connectionState());
}
