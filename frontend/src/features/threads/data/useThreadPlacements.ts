import { useCallback, useEffect, useMemo, useState } from "react";
import { listThreadPlacements, placeThread, type PersonPlacementEvent, type ThreadPlacement } from "../../../api/threads/placementsApi";
import type { ThreadSummary } from "../../../api/threads/threadDecoders";
import { reportUiError, toUiError, type UiError } from "../../../errors/uiError";
import { useLoad } from "../../../shared/loading/useLoad";
import { writeStoredString } from "../../../shared/storage/storedString";
import { nextWakeAt } from "../list/inboxPlacement";

export interface ThreadPlacements {
  /** The person's settled and snoozed Threads by ID; empty until loaded. */
  readonly byThread: ReadonlyMap<string, ThreadPlacement>;
  /** The time the list's places are read at: it moves on when a snooze ends. */
  readonly now: number;
  readonly place: (threadId: string, event: PersonPlacementEvent, snoozedUntil?: Date) => void;
  /** The last settle, snooze or wake that failed, until the next one succeeds. */
  readonly error: UiError | null;
}

const changedStorageKeyOf = (projectId: string) => `dmw.threadPlacementsChanged.${projectId}`;

/**
 * The person's own settled and snoozed Threads in the project (F44). A change here is told to
 * the split view's other pane through storage, as the corpus choice is; the clock moves on at
 * the next snooze's end, so a Thread wakes on time without a reload. When a snoozed Thread's
 * log moves (`threads`, the list the live feed keeps current), the placements are read again:
 * module C may have woken it.
 */
export function useThreadPlacements(projectId: string, threads: readonly ThreadSummary[] | null): ThreadPlacements {
  const load = useCallback((signal: AbortSignal) => listThreadPlacements(projectId, signal), [projectId]);
  const { state, refresh } = useLoad(load);
  const [now, setNow] = useState(() => Date.now());
  const [error, setError] = useState<UiError | null>(null);
  const byThread = useMemo(
    () => new Map(state.status === "loaded" ? state.value.map((placement) => [placement.threadId, placement] as const) : []),
    [state],
  );

  const snoozedActivity = (threads ?? [])
    .filter((thread) => byThread.get(thread.threadId)?.state === "snoozed")
    .map((thread) => `${thread.threadId}:${thread.lastEntryNumber}`)
    .join(",");
  const [readActivity, setReadActivity] = useState(snoozedActivity);
  if (readActivity !== snoozedActivity) {
    setReadActivity(snoozedActivity);
    if (readActivity !== "") refresh();
  }

  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === null || event.key === changedStorageKeyOf(projectId)) refresh();
    };
    window.addEventListener("storage", onStorage);
    return () => { window.removeEventListener("storage", onStorage); };
  }, [projectId, refresh]);

  const wakeAt = nextWakeAt(byThread.values(), now);
  useEffect(() => {
    if (wakeAt === null) return undefined;
    const timer = window.setTimeout(() => { setNow(Date.now()); }, Math.max(0, wakeAt - Date.now()));
    return () => { window.clearTimeout(timer); };
  }, [wakeAt]);

  const place = useCallback(
    (threadId: string, event: PersonPlacementEvent, snoozedUntil?: Date) => {
      placeThread(threadId, event, snoozedUntil?.toISOString() ?? null).then(
        () => {
          setError(null);
          setNow(Date.now());
          refresh();
          writeStoredString(changedStorageKeyOf(projectId), new Date().toISOString());
        },
        (caught: unknown) => {
          const failure = toUiError(caught);
          reportUiError(failure);
          setError(failure);
        },
      );
    },
    [projectId, refresh],
  );

  return { byThread, now, place, error };
}
