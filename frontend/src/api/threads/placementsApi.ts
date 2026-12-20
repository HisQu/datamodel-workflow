import type { UiError } from "../../errors/uiError";
import { enumMembers, type ApiSchema } from "../apiSchema";
import { jsonBody, requestJson, requestWithoutContent } from "../http/httpClient";
import {
  readArray,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
} from "../http/jsonDecoding";
import { parseProblemDetails } from "../http/problemDetails";

/**
 * Settling and snoozing Threads in the signed-in person's own list (F44), as T3 Code does.
 * The placement is theirs alone; routes: `server/src/dmw/api/routes/threads/placements.py`.
 */

export type PlacementState = ApiSchema<"PlacementState">;
export type PlacementEvent = ApiSchema<"PlacementEvent">;
/** What a person does; `thread_woke` and `auto_settle` are module C's own. */
export type PersonPlacementEvent = Exclude<PlacementEvent, "thread_woke" | "auto_settle">;

const PLACEMENT_STATES = enumMembers<PlacementState>({ active: true, settled: true, snoozed: true, woke: true });

export interface ThreadPlacement {
  readonly threadId: string;
  readonly state: PlacementState;
  /** ISO 8601, while pinned: the person's Pinned section holds it, unless it is snoozed. */
  readonly pinnedAt: string | null;
  /** While pinned and dragged into place: its place in the person's last pin order, from 0 (T3 Code's `pinOrderKey`). */
  readonly pinRank: number | null;
  /** ISO 8601, while settled. */
  readonly settledAt: string | null;
  /** ISO 8601: when the snooze began; a person's input asked for after it wakes the Thread early. */
  readonly snoozedAt: string | null;
  /** ISO 8601: when the snooze ends. */
  readonly snoozedUntil: string | null;
  /** ISO 8601, while `woke`: when the Thread woke the snooze (work started, or a person step for this person). */
  readonly wokeAt: string | null;
  /** ISO 8601: when the person last brought it back to the active list; the active order counts it. */
  readonly returnedAt: string | null;
}

function decodePlacement(body: unknown): ThreadPlacement {
  const placement = readObject(body, "Thread placement");
  return {
    threadId: readString(placement, "thread_id"),
    state: readOneOf(placement, "state", PLACEMENT_STATES),
    pinnedAt: readNullableString(placement, "pinned_at"),
    pinRank: readNullableInteger(placement, "pin_rank"),
    settledAt: readNullableString(placement, "settled_at"),
    snoozedAt: readNullableString(placement, "snoozed_at"),
    snoozedUntil: readNullableString(placement, "snoozed_until"),
    wokeAt: readNullableString(placement, "woke_at"),
    returnedAt: readNullableString(placement, "returned_at"),
  };
}

/** The Threads the person placed in the project; every other Thread is active and unpinned. */
export function listThreadPlacements(projectId: string, signal?: AbortSignal): Promise<readonly ThreadPlacement[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/thread-placements`,
    signal,
    decodeResponse: (body) => readArray(body, "Thread placements", decodePlacement),
  });
}

/** What one Settle did (module C's `SettleOutcome`): settled, also ended, settled though its end was refused, or
 * refused. */
export type SettleOutcome = ApiSchema<"SettleOutcome">;
const SETTLE_OUTCOMES = enumMembers<SettleOutcome>({ settled: true, ended: true, end_refused: true, refused: true });

export interface SettledRun {
  readonly threadId: string;
  readonly outcome: SettleOutcome;
  /** Why its end (`end_refused`) or its Settle (`refused`) was refused. */
  readonly problem: UiError | null;
}

function decodeSettledRun(body: unknown): SettledRun {
  const settled = readObject(body, "settled Run");
  const problem = settled["problem"] === null ? null : parseProblemDetails(settled["problem"]);
  return {
    threadId: readString(settled, "thread_id"),
    outcome: readOneOf(settled, "outcome", SETTLE_OUTCOMES),
    problem: problem === null ? null : { kind: "problem", problem },
  };
}

/**
 * Settle the person's Runs, each in turn, past any refused: module C's one Settle, which also ends a Run that waits for
 * their input where their preference says so, and says per Run what it did (IM-THREADS, 1 Dec and 15 Dec).
 */
export function settleRuns(
  projectId: string,
  threadIds: readonly string[],
  mayEnd: boolean,
): Promise<readonly SettledRun[]> {
  // `mayEnd`: the person was told this Settle may end them; module C still decides which it ends.
  const body = { thread_ids: [...threadIds], may_end: mayEnd } satisfies ApiSchema<"SettleRunsBody">;
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/threads/settle`,
    body: jsonBody(body),
    decodeResponse: (response) => readArray(response, "settled Runs", decodeSettledRun),
  });
}

/** Un-settle, snooze (until `snoozedUntil`), wake, pin or unpin a Thread in the person's list; Settle is
 * `settleRuns`. */
export function placeThread(
  threadId: string,
  event: PersonPlacementEvent,
  snoozedUntil: string | null = null,
): Promise<ThreadPlacement> {
  const body = { event, snoozed_until: snoozedUntil } satisfies ApiSchema<"PlaceThreadBody">;
  return requestJson({
    method: "POST",
    path: `/threads/${encodeURIComponent(threadId)}/placement`,
    body: jsonBody(body),
    decodeResponse: decodePlacement,
  });
}

/**
 * The person's pinned Threads in the project in a new order, in one request. Module C gives
 * the places and skips a Thread no longer pinned, so a stale tab can't re-pin one.
 */
export function orderPinnedThreads(projectId: string, threadIds: readonly string[]): Promise<void> {
  const body = { thread_ids: [...threadIds] } satisfies ApiSchema<"PinOrderBody">;
  return requestWithoutContent({
    method: "PUT",
    path: `/projects/${encodeURIComponent(projectId)}/thread-placements/pin-order`,
    body: jsonBody(body),
  });
}
