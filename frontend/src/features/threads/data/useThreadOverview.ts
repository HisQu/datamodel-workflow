import { useCallback, useEffect } from "react";
import type { EntryKind } from "../../../api/threads/liveMessages";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { readThread } from "../../../api/threads/threadsApi";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";
import type { LiveThreadSnapshot } from "../live/threadLiveClient";

/** Entries after which title, settings, host, connector or Workflow may read differently. */
const OVERVIEW_CHANGING_KINDS: ReadonlySet<EntryKind> = new Set<EntryKind>([
  "settings_changed",
  "title_changed",
  "host_changed",
  "hosting_changed",
  "workflow_event",
  "turn_finished",
  "tool_turn_finished",
  "human_step_requested",
  "human_input",
  // A message may wait until its sender takes the Thread over (R2).
  "message",
]);

/**
 * The Thread's overview (`GET /threads/{id}`), read again in the background when an entry
 * arrives that changes what it says, or when the live state names another host or
 * connector. The live state itself (state, open turn, progress) is read from the socket.
 */
export function useThreadOverview(threadId: string, live: LiveThreadSnapshot | undefined): LoadHandle<ThreadOverview> {
  const load = useCallback((signal: AbortSignal) => readThread(threadId, signal), [threadId]);
  const handle = useLoad(load);
  const { state, refresh } = handle;
  const stale = state.status === "loaded" && overviewIsStale(state.value, live);

  useEffect(() => {
    if (stale) {
      refresh();
    }
  }, [stale, refresh]);

  return handle;
}

/** Whether the live log or state says more than the overview read: then it is read again. Pure. */
export function overviewIsStale(overview: ThreadOverview, live: LiveThreadSnapshot | undefined): boolean {
  return (
    live !== undefined &&
    (live.log.entries.some((entry) => entry.number > overview.lastEntryNumber && OVERVIEW_CHANGING_KINDS.has(entry.payload.kind)) ||
      (live.state !== null &&
        (live.state.host !== overview.host || live.state.attached_connector !== overview.attachedConnector || live.state.state !== overview.state)))
  );
}
