import { useCallback } from "react";
import { readThread } from "../../../api/threads/threadsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { useLoad } from "../../../shared/loading/useLoad";
import { lastNumberOf } from "../live/threadLog";
import { useLiveThread } from "../live/threadLiveContext";
import { threadDisplayStatus, threadStatusFacts, type ThreadDisplayStatus } from "../status/threadStatus";
import { useReadUpTo } from "./readMarks";

export interface ThreadRowFacts {
  readonly status: ThreadDisplayStatus;
  /** `null` until the Thread's overview is known. */
  readonly lastEntryNumber: number | null;
  readonly unread: boolean;
  /** ISO 8601: the list's time, or a newer entry's that arrived live. */
  readonly lastActivityAt: string;
}

const noOverview = () => Promise.resolve(null);

/**
 * A row of the Thread list, kept current: the list gives title, state and host; while
 * `follow` is set, the overview and the live socket add the status and the unread marker.
 * The live subscription starts at the last entry, so a row costs one entry, not the log.
 */
export function useThreadRowFacts(summary: ThreadSummary, follow: boolean): ThreadRowFacts {
  const { threadId } = summary;
  const load = useCallback((signal: AbortSignal) => (follow ? readThread(threadId, signal) : noOverview()), [follow, threadId]);
  const { state: overview } = useLoad(load);
  const known = overview.status === "loaded" ? overview.value : null;
  const live = useLiveThread(threadId, known === null ? null : Math.max(0, known.lastEntryNumber - 1));
  const readUpTo = useReadUpTo(threadId);

  const newestHeld = live?.log.entries.at(-1)?.at;
  const lastActivityAt = newestHeld !== undefined && Date.parse(newestHeld) > Date.parse(summary.lastEntryAt) ? newestHeld : summary.lastEntryAt;
  if (known === null) {
    return { status: summary.state, lastEntryNumber: null, unread: readUpTo === null, lastActivityAt };
  }
  const liveLast = live === undefined ? 0 : Math.max(lastNumberOf(live.log), live.state?.last_entry_number ?? 0);
  const lastEntryNumber = Math.max(known.lastEntryNumber, liveLast);
  return {
    status: threadDisplayStatus(threadStatusFacts(known, live?.state ?? null, live?.log.entries ?? [])),
    lastEntryNumber,
    unread: readUpTo === null || readUpTo < lastEntryNumber,
    lastActivityAt,
  };
}
