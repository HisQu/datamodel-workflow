import { enumMembers, type ApiSchema } from "../apiSchema";
import { jsonBody, requestJson } from "../http/httpClient";
import { readArray, readNullableString, readObject, readOneOf, readString } from "../http/jsonDecoding";

/**
 * Settling and snoozing Threads in the signed-in person's own list (F44), as T3 Code does.
 * The placement is theirs alone; routes: `server/src/dmw/api/routes/threads/placements.py`.
 */

export type PlacementState = ApiSchema<"PlacementState">;
export type PlacementEvent = ApiSchema<"PlacementEvent">;
/** What a person does; `thread_asked` is module C's own, from the Thread's log. */
export type PersonPlacementEvent = Exclude<PlacementEvent, "thread_asked">;

const PLACEMENT_STATES = enumMembers<PlacementState>({ active: true, settled: true, snoozed: true, woke: true });

export interface ThreadPlacement {
  readonly threadId: string;
  readonly state: PlacementState;
  /** ISO 8601, while settled. */
  readonly settledAt: string | null;
  /** ISO 8601: when the snooze began; input asked for or a failure after it wakes the Thread early. */
  readonly snoozedAt: string | null;
  /** ISO 8601: when the snooze ends. */
  readonly snoozedUntil: string | null;
  /** ISO 8601, while `woke`: when the Thread asked for input or failed (module C records it). */
  readonly wokeAt: string | null;
}

function decodePlacement(body: unknown): ThreadPlacement {
  const placement = readObject(body, "Thread placement");
  return {
    threadId: readString(placement, "thread_id"),
    state: readOneOf(placement, "state", PLACEMENT_STATES),
    settledAt: readNullableString(placement, "settled_at"),
    snoozedAt: readNullableString(placement, "snoozed_at"),
    snoozedUntil: readNullableString(placement, "snoozed_until"),
    wokeAt: readNullableString(placement, "woke_at"),
  };
}

/** The Threads the person settled or snoozed in the project; every other Thread is active. */
export function listThreadPlacements(projectId: string, signal?: AbortSignal): Promise<readonly ThreadPlacement[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/thread-placements`,
    signal,
    decodeResponse: (body) => readArray(body, "Thread placements", decodePlacement),
  });
}

/** Settle, un-settle, snooze (until `snoozedUntil`) or wake a Thread in the person's list. */
export function placeThread(threadId: string, event: PersonPlacementEvent, snoozedUntil: string | null = null): Promise<ThreadPlacement> {
  const body = { event, snoozed_until: snoozedUntil } satisfies ApiSchema<"PlaceThreadBody">;
  return requestJson({
    method: "POST",
    path: `/threads/${encodeURIComponent(threadId)}/placement`,
    body: jsonBody(body),
    decodeResponse: decodePlacement,
  });
}
