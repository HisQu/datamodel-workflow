import { useCallback, useEffect } from "react";
import type { EntryKind } from "../../../api/threads/liveMessages";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { readThread } from "../../../api/threads/threadsApi";
import { useLoad, type LoadHandle } from "../../../shared/loading/useLoad";
import type { LiveThreadSnapshot } from "../live/threadLiveClient";

/** Entries after which title, settings, host, connector or Workflow may read differently. */
const OVERVIEW_CHANGING_KINDS: ReadonlySet<EntryKind> = new Set<EntryKind>([
  "settings_changed",
  "host_changed",
  "hosting_changed",
  "workflow_event",
  "turn_finished",
  "tool_turn_finished",
  "human_step_requested",
  "human_input",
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
  const overview = state.status === "loaded" ? state.value : null;

  const stale =
    overview !== null &&
    live !== undefined &&
    (live.log.entries.some((entry) => entry.number > overview.lastEntryNumber && OVERVIEW_CHANGING_KINDS.has(entry.payload.kind)) ||
      (live.state !== null &&
        (live.state.host !== overview.host ||
          live.state.attached_connector !== overview.attachedConnector ||
          live.state.state !== overview.state)));

  useEffect(() => {
    if (stale) {
      refresh();
    }
  }, [stale, refresh]);

  return handle;
}
