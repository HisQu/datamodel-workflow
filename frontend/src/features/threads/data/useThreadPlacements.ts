import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  listThreadPlacements,
  orderPinnedThreads,
  placeThread,
  settleRuns,
  type PersonPlacementEvent,
  type SettledRun,
  type ThreadPlacement,
} from "../../../api/threads/placementsApi";
import { THREAD_LIST_LIMIT } from "../../../api/threads/threadsApi";
import { reportUiError, toUiError, UiErrorException, type UiError } from "../../../errors/uiError";
import { useLoad } from "../../../shared/loading/useLoad";
import { rereadReviewInbox } from "../../reviews";
import { writeStoredString } from "../../../shared/storage/storedString";
import { inboxPlace, nextWakeAt } from "../list/inboxPlacement";
import type { DropPlan } from "../list/threadDrops";
import { useLiveProject } from "../live/threadLiveContext";

export interface ThreadPlacements {
  /** The person's placed (pinned, settled or snoozed) Threads by ID; empty until loaded. */
  readonly byThread: ReadonlyMap<string, ThreadPlacement>;
  /** The time the list's places are read at: it moves on when a snooze ends. */
  readonly now: number;
  /** A settle is module C's one Settle (`settleRuns`), which ends a Run where the person chose so; `mayEnd`: their row
   * told them so. */
  readonly place: (threadId: string, event: PersonPlacementEvent, snoozedUntil?: Date, mayEnd?: boolean) => void;
  /** A drop in the sidebar: its changes one after the other, then the new pin order; one refresh. `ending`: the Runs
   * whose rows told the person a settle ends them. */
  readonly drop: (plan: DropPlan, ending: ReadonlySet<string>) => void;
  /** Settle the Threads in one Settle, past any refused; one refresh. Resolves to those refused or not ended. */
  readonly settleAll: (threadIds: readonly string[], mayEnd: boolean) => Promise<readonly SettleFailure[]>;
  /** The last placement write that failed, until the next one succeeds. */
  readonly error: PlacementFailure | null;
}

export interface PlacementFailure {
  readonly error: UiError;
  /** A Settle that settled the Run but whose end was refused: its Thread ID, so it is named; else `null`. */
  readonly settledNotEnded: string | null;
}

export interface SettleFailure {
  readonly threadId: string;
  /** Module C's outcome: `refused`, not settled; `end_refused`, settled, but it waits on. */
  readonly outcome: "refused" | "end_refused";
  readonly error: UiError;
}

/** The Runs module C's Settle refused or settled without the end it meant, in order (`settleRuns`). */
export function settleFailures(settled: readonly SettledRun[]): readonly SettleFailure[] {
  return settled.flatMap(({ threadId, outcome, problem }) => {
    if (outcome !== "refused" && outcome !== "end_refused") return [];
    const error: UiError = problem ?? { kind: "unexpected", cause: new Error(outcome) };
    return [{ threadId, outcome, error }];
  });
}

class SettleFailed extends UiErrorException {
  readonly failure: SettleFailure;

  constructor(failure: SettleFailure) {
    super(failure.error);
    this.failure = failure;
  }
}

/** Settle Runs with module C's one Settle; a refusal or a refused end fails the write, as any refused write does. */
async function settleOrFail(projectId: string, threadId: string, mayEnd: boolean): Promise<void> {
  const [failure] = settleFailures(await settleRuns(projectId, [threadId], mayEnd));
  if (failure !== undefined) throw new SettleFailed(failure);
}

const changedStorageKeyOf = (projectId: string) => `dmw.threadPlacementsChanged.${projectId}`;

/**
 * The person's own settled and snoozed Threads in the project (F44). A change here is told to
 * the split view's other pane through storage, as the corpus choice is; the clock moves on at
 * the next snooze's end, so a Thread wakes on time without a reload. Module C says on the live
 * socket when the person's placements changed, a snooze it woke among them; they are read
 * again then (the project feed's `placementsChanged`).
 */
export function useThreadPlacements(projectId: string): ThreadPlacements {
  const load = useCallback((signal: AbortSignal) => listThreadPlacements(projectId, signal), [projectId]);
  const { state, refresh } = useLoad(load);
  const [now, setNow] = useState(() => Date.now());
  const [error, setError] = useState<PlacementFailure | null>(null);
  const byThread = useMemo(
    () =>
      new Map(
        state.status === "loaded" ? state.value.map((placement) => [placement.threadId, placement] as const) : [],
      ),
    [state],
  );

  const placementsChanged = useLiveProject(projectId, THREAD_LIST_LIMIT)?.placementsChanged ?? 0;
  const [readChange, setReadChange] = useState(placementsChanged);
  if (readChange !== placementsChanged) {
    setReadChange(placementsChanged);
    refresh();
  }

  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === null || event.key === changedStorageKeyOf(projectId)) refresh();
    };
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener("storage", onStorage);
    };
  }, [projectId, refresh]);

  const wakeAt = nextWakeAt(byThread.values(), now);
  useEffect(() => {
    if (wakeAt === null) return undefined;
    const timer = window.setTimeout(
      () => {
        setNow(Date.now());
      },
      Math.max(0, wakeAt - Date.now()),
    );
    return () => {
      window.clearTimeout(timer);
    };
  }, [wakeAt]);

  const changed = useCallback(() => {
    setNow(Date.now());
    refresh();
    rereadReviewInbox(projectId);
    writeStoredString(changedStorageKeyOf(projectId), new Date().toISOString());
  }, [projectId, refresh]);
  const write = useCallback(
    (writes: () => Promise<unknown>) => {
      writes().then(
        () => {
          setError(null);
          changed();
        },
        (caught: unknown) => {
          const failure = toUiError(caught);
          reportUiError(failure);
          const settled = caught instanceof SettleFailed && caught.failure.outcome === "end_refused";
          setError({ error: failure, settledNotEnded: settled ? caught.failure.threadId : null });
          // Settled all the same: the list shows it so.
          if (settled) changed();
        },
      );
    },
    [changed],
  );
  const settleAll = useCallback(
    async (threadIds: readonly string[], mayEnd: boolean) => {
      let failures: readonly SettleFailure[];
      try {
        failures = settleFailures(await settleRuns(projectId, threadIds, mayEnd));
      } catch (caught: unknown) {
        const error = toUiError(caught);
        failures = threadIds.map((threadId) => ({ threadId, outcome: "refused" as const, error }));
      }
      changed();
      return failures;
    },
    [changed, projectId],
  );
  const place = useCallback(
    (threadId: string, event: PersonPlacementEvent, snoozedUntil?: Date, mayEnd = false) => {
      write(() =>
        event === "settle"
          ? settleOrFail(projectId, threadId, mayEnd)
          : placeThread(threadId, event, snoozedUntil?.toISOString() ?? null),
      );
    },
    [projectId, write],
  );
  const drop = useCallback(
    (plan: DropPlan, ending: ReadonlySet<string>) => {
      if (plan.changes.length === 0 && plan.pinOrder === null) return;
      write(async () => {
        for (const { threadId, event } of plan.changes)
          await (event === "settle"
            ? settleOrFail(projectId, threadId, ending.has(threadId))
            : placeThread(threadId, event));
        if (plan.pinOrder !== null) await orderPinnedThreads(projectId, plan.pinOrder);
      });
    },
    [projectId, write],
  );

  return { byThread, now, place, drop, settleAll, error };
}

/**
 * What the person set aside follows their placements (module C's `set_aside`), so their inbox, and the top
 * bar's count of it, is read again when module C says on the live socket that their placements changed (a
 * settled Run asked them again, another device settled one) or the other pane changed them. Their own writes
 * here read it in `changed`.
 */
export function useInboxFollowsPlacements(projectId: string): void {
  const placementsChanged = useLiveProject(projectId, THREAD_LIST_LIMIT)?.placementsChanged ?? 0;
  const seen = useRef(placementsChanged);
  useEffect(() => {
    if (seen.current === placementsChanged) return;
    seen.current = placementsChanged;
    rereadReviewInbox(projectId);
  }, [projectId, placementsChanged]);
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === changedStorageKeyOf(projectId)) rereadReviewInbox(projectId);
    };
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener("storage", onStorage);
    };
  }, [projectId]);
}

/**
 * Opening a Thread ends its Woke badge (Johannes, 27 Oct: "Woke stays until opened"), by any
 * path: the sidebar, the Threads page, a search hit or a link (Sol S5). Once per opening.
 */
export function useAcknowledgeWoke(projectId: string, threadId: string): void {
  const placements = useThreadPlacements(projectId);
  const woke = inboxPlace(placements.byThread.get(threadId), placements.now) === "woke";
  const { place } = placements;
  const acknowledged = useRef<string | null>(null);
  useEffect(() => {
    if (woke && acknowledged.current !== threadId) {
      acknowledged.current = threadId;
      place(threadId, "wake");
    }
  }, [woke, threadId, place]);
}
