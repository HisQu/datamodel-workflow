import { enumMembers, type ApiSchema } from "../apiSchema";
import {
  isJsonObject,
  JsonContractError,
  readArray,
  readBoolean,
  readInteger,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import { readThreadBindings, readThreadEntry, readThreadSettings, type ThreadBindings, type ThreadEntry, type ThreadSettings } from "./liveMessages";

/**
 * The Thread routes' response bodies (`server/src/dmw/api/routes/threads/bodies.py`), checked
 * and turned into the web app's names. Settings, bindings and entries are module C's own
 * models and are checked against the live schema (`liveMessages.ts`).
 */

export type ThreadState = ApiSchema<"ThreadState">;
export type TurnState = ApiSchema<"TurnState">;
export type TurnKind = ApiSchema<"TurnKind">;
export type StepProgressState = ApiSchema<"StepProgressState">;
export type HostOfferState = ApiSchema<"HostOfferState">;

export const THREAD_STATES = enumMembers<ThreadState>({ saved: true, live: true, closed: true });
export const TURN_STATES = enumMembers<TurnState>({
  queued: true,
  dispatched: true,
  running: true,
  cancelling: true,
  completed: true,
  failed: true,
  cancelled: true,
});
const TURN_KINDS = enumMembers<TurnKind>({ reply: true, step: true });
export const STEP_PROGRESS_STATES = enumMembers<StepProgressState>({
  not_due: true,
  due: true,
  in_progress: true,
  done: true,
  failed: true,
  skipped: true,
});
const HOST_OFFER_STATES = enumMembers<HostOfferState>({
  pending: true,
  accepted: true,
  declined: true,
  withdrawn: true,
  expired: true,
});

export interface OpenTurn {
  readonly turnId: string;
  /** `null` while the server writes the turn's record. */
  readonly state: TurnState | null;
  readonly turnKind: TurnKind;
  readonly stepKey: string | null;
  readonly requestEntry: number;
}

/** `GET /threads/{id}`: everything the page header and the composer need. */
export interface ThreadOverview {
  readonly threadId: string;
  readonly projectId: string;
  readonly title: string;
  /** The fork point `<thread id>#<number>`, or `null` for a started Thread. */
  readonly parent: string | null;
  readonly firstOwnNumber: number;
  readonly state: ThreadState;
  /** User ID. */
  readonly host: string;
  readonly attachedConnector: string | null;
  readonly connectorOnline: boolean;
  /** The Workflow `VersionRef`, or `null` for a free Thread. */
  readonly workflow: string | null;
  readonly workflowActive: boolean;
  readonly workflowCompleted: boolean;
  readonly workflowProgress: Readonly<Record<string, StepProgressState>>;
  readonly settings: ThreadSettings;
  readonly bindings: ThreadBindings;
  readonly lastEntryNumber: number;
  readonly openTurn: OpenTurn | null;
  readonly openHumanStepEntry: number | null;
}

/** One row of `GET /projects/{p}/threads` and `GET /threads/{id}/forks`. */
export interface ThreadSummary {
  readonly threadId: string;
  readonly title: string;
  readonly parent: string | null;
  readonly state: ThreadState;
  readonly host: string;
  /** ISO 8601. */
  readonly lastEntryAt: string;
}

export interface EntriesPage {
  readonly entries: readonly ThreadEntry[];
  /** The path's last number now. */
  readonly lastEntryNumber: number;
}

export interface TurnSummary {
  readonly turnId: string;
  readonly state: TurnState;
}

export interface HostOffer {
  readonly offerId: string;
  readonly threadId: string;
  readonly fromUser: string;
  readonly toUser: string;
  readonly state: HostOfferState;
  readonly expiresAt: string;
}

export interface ThreadSearchHit {
  /** `<thread id>#<number>`, or `null` when the title matched. */
  readonly entry: string | null;
  readonly threadId: string;
  readonly threadTitle: string;
  readonly authorUserId: string | null;
  readonly at: string;
  readonly snippet: string;
}

export function decodeThreadOverview(body: unknown): ThreadOverview {
  const thread = readObject(body, "Thread");
  const openTurn = thread["open_turn"];
  return {
    threadId: readString(thread, "thread_id"),
    projectId: readString(thread, "project_id"),
    title: readString(thread, "title"),
    parent: readNullableString(thread, "parent"),
    firstOwnNumber: readInteger(thread, "first_own_number"),
    state: readOneOf(thread, "state", THREAD_STATES),
    host: readString(thread, "host"),
    attachedConnector: readNullableString(thread, "attached_connector"),
    connectorOnline: readBoolean(thread, "connector_online"),
    workflow: readNullableString(thread, "workflow"),
    workflowActive: readBoolean(thread, "workflow_active"),
    workflowCompleted: readBoolean(thread, "workflow_completed"),
    workflowProgress: readStepProgress(thread["workflow_progress"]),
    settings: readThreadSettings(thread["settings"]),
    bindings: readThreadBindings(thread["bindings"]),
    lastEntryNumber: readInteger(thread, "last_entry_number"),
    openTurn: openTurn === null ? null : decodeOpenTurn(readObject(openTurn, "open turn")),
    openHumanStepEntry: readNullableInteger(thread, "open_human_step_entry"),
  };
}

export function decodeThreadSummaries(body: unknown): readonly ThreadSummary[] {
  return readArray(body, "Threads", (item) => {
    const thread = readObject(item, "Thread");
    return {
      threadId: readString(thread, "thread_id"),
      title: readString(thread, "title"),
      parent: readNullableString(thread, "parent"),
      state: readOneOf(thread, "state", THREAD_STATES),
      host: readString(thread, "host"),
      lastEntryAt: readString(thread, "last_entry_at"),
    };
  });
}

export function decodeEntriesPage(body: unknown): EntriesPage {
  const page = readObject(body, "entries page");
  return {
    entries: readArray(page["entries"], "entries", readThreadEntry),
    lastEntryNumber: readInteger(page, "last_entry_number"),
  };
}

export function decodeTurnSummary(body: unknown): TurnSummary {
  const turn = readObject(body, "turn");
  return { turnId: readString(turn, "turn_id"), state: readOneOf(turn, "state", TURN_STATES) };
}

export function decodeHostOffer(body: unknown): HostOffer {
  const offer = readObject(body, "host offer");
  return {
    offerId: readString(offer, "offer_id"),
    threadId: readString(offer, "thread_id"),
    fromUser: readString(offer, "from_user"),
    toUser: readString(offer, "to_user"),
    state: readOneOf(offer, "state", HOST_OFFER_STATES),
    expiresAt: readString(offer, "expires_at"),
  };
}

export function decodeSearchHits(body: unknown): readonly ThreadSearchHit[] {
  return readArray(body, "search hits", (item) => {
    const hit = readObject(item, "search hit");
    return {
      entry: readNullableString(hit, "entry"),
      threadId: readString(hit, "thread_id"),
      threadTitle: readString(hit, "thread_title"),
      authorUserId: readNullableString(hit, "author_user_id"),
      at: readString(hit, "at"),
      snippet: readString(hit, "snippet"),
    };
  });
}

function decodeOpenTurn(turn: JsonObject): OpenTurn {
  return {
    turnId: readString(turn, "turn_id"),
    state: turn["state"] === null ? null : readOneOf(turn, "state", TURN_STATES),
    turnKind: readOneOf(turn, "turn_kind", TURN_KINDS),
    stepKey: readNullableString(turn, "step_key"),
    requestEntry: readInteger(turn, "request_entry"),
  };
}

function readStepProgress(value: unknown): Readonly<Record<string, StepProgressState>> {
  if (!isJsonObject(value)) {
    throw new JsonContractError('Expected "workflow_progress" to be a JSON object.');
  }
  return Object.fromEntries(
    Object.keys(value).map((stepKey) => [stepKey, readOneOf(value, stepKey, STEP_PROGRESS_STATES)] as const),
  );
}
