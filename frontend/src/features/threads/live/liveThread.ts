import type { ThreadStateMessage } from "../../../api/threads/liveMessages";
import type { UiError } from "../../../errors/uiError";
import { emptyThreadLog, type ThreadLog } from "./threadLog";
import { NO_PROGRESS, type TurnProgressMap } from "./turnProgress";

/** A watched Thread's log and how it arrives: the entries slice. */
export interface LiveThreadEntries {
  readonly log: ThreadLog;
  /** `refilling`: reading missed entries over HTTP before following again. */
  readonly delivery: "subscribing" | "following" | "refilling" | "failed";
  /** Why the delivery failed; `null` once the Run is followed again. */
  readonly error: UiError | null;
  readonly loadingEarlier: boolean;
  /** Why the last read of earlier entries failed; `null` once one is asked for again. */
  readonly earlierError: UiError | null;
}

/**
 * What the app knows live about one watched Thread, as three slices that change apart, so a reader of one is not
 * rendered for another (M4 P3): the entries, the run facts (the latest `thread_state`, `null` before the first) and
 * each open turn's progress by turn ID, the open turn's and its agent's tool runs' (R3-2). Replaced, never changed.
 */
export interface LiveThread {
  readonly entries: LiveThreadEntries;
  readonly state: ThreadStateMessage | null;
  readonly progress: TurnProgressMap;
}

export interface LiveThreadChanges {
  readonly entries?: Partial<LiveThreadEntries>;
  readonly state?: ThreadStateMessage;
  readonly progress?: TurnProgressMap;
}

/** A Thread just watched, its log starting after `startAfter`. */
export function watchedThread(threadId: string, startAfter: number): LiveThread {
  return {
    entries: {
      log: emptyThreadLog(threadId, startAfter),
      delivery: "subscribing",
      error: null,
      loadingEarlier: false,
      earlierError: null,
    },
    state: null,
    progress: NO_PROGRESS,
  };
}

/** `live` with `changes`; each slice keeps its identity unless one of its own values moves. Pure. */
export function withLiveChanges(live: LiveThread, { entries = {}, ...others }: LiveThreadChanges): LiveThread {
  const moved = (Object.keys(entries) as (keyof LiveThreadEntries)[]).some((key) => entries[key] !== live.entries[key]);
  return { ...live, ...others, entries: moved ? { ...live.entries, ...entries } : live.entries };
}
