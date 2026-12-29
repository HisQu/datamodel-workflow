import type { ApiSchema } from "../apiSchema";
import { requestJson } from "../http/httpClient";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableInteger,
  readObject,
  readOneOf,
  readString,
} from "../http/jsonDecoding";
import {
  BATCH_STATES,
  decodeCounts,
  nullableOneOf,
  PAUSE_REASONS,
  projectBatches,
  type BatchItemState,
  type BatchState,
  type PauseReason,
} from "./batchesApi";

/** A project's batches of several documents, in two groups (`docs/components/workflows.md`, As built: batch runs). */

export type BatchGroup = ApiSchema<"BatchGroup">;

export interface BatchListing {
  readonly batchId: string;
  readonly title: string;
  readonly workflow: string;
  readonly state: BatchState;
  readonly pauseReason: PauseReason | null;
  readonly unitCount: number;
  /** The documents a reviewed plan's units take; `null` for a scope batch. */
  readonly documentCount: number | null;
  readonly counts: Readonly<Record<BatchItemState, number>>;
  readonly createdBy: string;
  readonly createdAt: string;
}

/** Each group newest first; `total` and `own` count beyond the page. */
export interface BatchListings extends Readonly<Record<BatchGroup, readonly BatchListing[]>> {
  readonly total: number;
  /** The reader's own unfinished batches: with a Run that waits for a person, paused, running. */
  readonly own: { readonly waitingForHuman: number; readonly paused: number; readonly running: number };
  /** Whether a group has more after the last one listed. */
  readonly older: Readonly<Record<BatchGroup, boolean>>;
  /** Goes with a page's cursor; an answer with another one replaces the pages read. */
  readonly membership: string;
}

function decodeListing(value: unknown): BatchListing {
  const batch = readObject(value, "batch listing");
  return {
    batchId: readString(batch, "batch_id"),
    title: readString(batch, "title"),
    workflow: readString(batch, "workflow"),
    state: readOneOf(batch, "state", BATCH_STATES),
    pauseReason: nullableOneOf(batch, "pause_reason", PAUSE_REASONS),
    unitCount: readInteger(batch, "unit_count"),
    documentCount: readNullableInteger(batch, "document_count"),
    counts: decodeCounts(batch["counts"]),
    createdBy: readString(batch, "created_by"),
    createdAt: readString(batch, "created_at"),
  };
}

function decodeListings(body: unknown): BatchListings {
  const listed = readObject(body, "batches");
  const own = readObject(listed["own"], "own");
  const older = readObject(listed["older"], "older");
  return {
    total: readInteger(listed, "total"),
    own: {
      waitingForHuman: readInteger(own, "waiting_for_human"),
      paused: readInteger(own, "paused"),
      running: readInteger(own, "running"),
    },
    unfinished: readArray(listed["unfinished"], "unfinished", decodeListing),
    finished: readArray(listed["finished"], "finished", decodeListing),
    older: { unfinished: readBoolean(older, "unfinished"), finished: readBoolean(older, "finished") },
    membership: readString(listed, "membership"),
  };
}

export function listBatches(projectId: string, signal?: AbortSignal): Promise<BatchListings> {
  return requestJson({ method: "GET", path: projectBatches(projectId), signal, decodeResponse: decodeListings });
}
