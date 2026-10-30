import { enumMembers, type ApiSchema } from "../apiSchema";
import {
  isJsonObject,
  JsonContractError,
  readArray,
  readBoolean,
  readInteger,
  readIntegers,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import {
  readAwaitingApproval,
  readThreadBindings,
  readThreadEntry,
  readThreadListing,
  readThreadSettings,
  type AwaitingApproval,
  type ThreadBindings,
  type ThreadEntry,
  type ThreadListing,
  type ThreadSettings,
} from "./liveMessages";

/**
 * The Thread routes' response bodies (`server/src/dmw/api/routes/threads/bodies.py`), checked
 * and turned into the web app's names. Settings, bindings and entries are module C's own
 * models and are checked against the live schema (`liveMessages.ts`).
 */

export type ThreadState = ApiSchema<"ThreadState">;
export type TurnState = ApiSchema<"TurnState">;
export type TurnKind = ApiSchema<"TurnKind">;
export type TurnExecutor = ApiSchema<"TurnExecutor">;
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
export const TURN_EXECUTORS = enumMembers<TurnExecutor>({ agent: true, tool: true });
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
  requested: true,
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
  /** Who runs it: the agent, or a tool. */
  readonly executor: TurnExecutor;
  readonly stepKey: string | null;
  readonly requestEntry: number;
  /** When it was requested: what its elapsed time counts from. */
  readonly requestedAt: string;
  /** It waits for its tool's approval on the host's PC, and runs once approved (TR-B1-01). */
  readonly awaitingApproval: boolean;
  /** The host's PC has had no free slot for it since then (ISO 8601); it starts by itself once one is free (X-2). */
  readonly waitingForSlotSince: string | null;
}

/** `GET /threads/{id}`: everything the page header and the composer need. */
/** A switch away from a Workflow (F126), as its entry recorded it. */
export interface Departure {
  /** The Workflow version left. */
  readonly workflow: string;
  /** Its furthest step that was done or skipped; `null` when none was. */
  readonly afterStep: string | null;
}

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
  /** Each switch away from a Workflow, in order, as its entry recorded it (F126): what the Thread followed before. */
  readonly departures: readonly Departure[];
  readonly workflowActive: boolean;
  readonly workflowCompleted: boolean;
  readonly workflowProgress: Readonly<Record<string, StepProgressState>>;
  /** The step the host runs the Workflow to (F100), until it is done or skipped. */
  readonly workflowRunTo: string | null;
  /** For each step, the steps on request a run to it skips (PC-4), from the server's runner. */
  readonly workflowRunSkips: Readonly<Record<string, readonly string[]>>;
  readonly settings: ThreadSettings;
  readonly bindings: ThreadBindings;
  readonly lastEntryNumber: number;
  readonly openTurn: OpenTurn | null;
  /** The open turn and its agent's tool runs that wait for their tool's approval, with the request the host may answer (TA-6). */
  readonly awaitingApprovals: readonly AwaitingApproval[];
  readonly openHumanStepEntry: number | null;
  /** The attached connector also runs other participants' turns (a server host); a PC's runs only its host's (R2). */
  readonly servesParticipants: boolean;
  /** Messages, by entry number, that wait until their sender holds the Thread and runs them on their own agent (T-6, R2). */
  readonly waitingForSender: readonly number[];
  /** Set when the Thread is a saved example run imported from a recording, not run here. */
  readonly importedExample: ImportedExample | null;
  /** Steps the Thread kept at its fork that read an item with a newer version now, until they run again. */
  readonly keptInputNotes: readonly KeptInputNote[];
}

/** A kept step read an item that has a newer version now: a quiet note, never a reason to rerun it. */
export interface KeptInputNote {
  readonly stepKey: string;
  /** The placeholder or tool input that read it. */
  readonly input: string;
  readonly read: string;
  readonly now: string;
}

export function readKeptInputNotes(value: unknown): readonly KeptInputNote[] {
  return readArray(value, "kept input changes", (item) => {
    const note = readObject(item, "kept input change");
    return { stepKey: readString(note, "step_key"), input: readString(note, "input"), read: readString(note, "read"), now: readString(note, "now") };
  });
}

/** When and with what an imported example Thread was recorded (Thread import). */
export interface ImportedExample {
  readonly recordedAt: string;
  readonly model: string;
  readonly connectorVersion: string;
}

/**
 * One line of the Thread list (`GET /projects/{p}/threads`, `GET /threads/{id}/forks`, and
 * the project feed of the live socket, Q-61, Q-62): enough for its status and unread marker
 * without reading the Thread.
 */
export interface ThreadSummary {
  readonly attachedConnector: string | null;
  readonly awaitingApprovals: NonNullable<ThreadListing["awaiting_approvals"]>;
  readonly subject?: string | null;
  /** What an "Edit an item" Thread edits, as its edit step names it (`editedItem.ts`); its line is filed under that item (ADR-0031 D2). */
  readonly editedItem?: string | null;
  readonly threadId: string;
  readonly projectId: string;
  readonly title: string;
  readonly parent: string | null;
  readonly state: ThreadState;
  readonly host: string;
  readonly lastEntryNumber: number;
  /** ISO 8601. */
  readonly lastEntryAt: string;
  /** `state` is `null` while the server writes the turn's record. */
  readonly openTurn: { readonly turnId: string; readonly state: TurnState | null; readonly awaitingApproval: boolean; readonly waitingForSlotSince: string | null } | null;
  readonly openHumanStepEntry: number | null;
  /** The last finished turn failed, and no turn was requested since. */
  readonly lastTurnFailed: boolean;
  readonly workflowStepFailed: boolean;
  /** ISO 8601: when the Thread was started or forked; the list's order counts it (F44, as T3 Code). */
  readonly createdAt: string;
  /** ISO 8601, or `null` before the first: the newest turn requested and finished, and the newest thing a person wrote. */
  readonly latestTurnRequestedAt: string | null;
  readonly latestTurnFinishedAt: string | null;
  readonly latestPersonWrittenAt: string | null;
  /** Neither working nor waiting for a person's input: module C accepts a settle or snooze (F44). */
  readonly canSettleOrSnooze: boolean;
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

/**
 * What waits for the signed-in user to decide, with what it is about (Q-60): an offer of the
 * host role made to them (`pending`), or a request for their role (`requested`, F55).
 */
export interface IncomingHostOffer extends HostOffer {
  readonly projectId: string;
  readonly threadTitle: string;
  /** Who gives the role: the host. */
  readonly fromDisplayName: string;
  /** Who takes it: for a request, who asks. */
  readonly toDisplayName: string;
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
    departures: thread["departures"] === undefined ? [] : readArray(thread["departures"], "departures", (item) => {
      const departure = readObject(item, "departure");
      return { workflow: readString(departure, "workflow"), afterStep: readNullableString(departure, "after_step") };
    }),
    workflowActive: readBoolean(thread, "workflow_active"),
    workflowCompleted: readBoolean(thread, "workflow_completed"),
    workflowProgress: readStepProgress(thread["workflow_progress"]),
    workflowRunTo: thread["workflow_run_to"] === undefined ? null : readNullableString(thread, "workflow_run_to"),
    workflowRunSkips: thread["workflow_run_skips"] === undefined ? {} : readStepLists(thread["workflow_run_skips"]),
    settings: readThreadSettings(thread["settings"]),
    bindings: readThreadBindings(thread["bindings"]),
    lastEntryNumber: readInteger(thread, "last_entry_number"),
    openTurn: openTurn === null ? null : decodeOpenTurn(readObject(openTurn, "open turn")),
    awaitingApprovals: thread["awaiting_approvals"] === undefined ? [] : readArray(thread["awaiting_approvals"], "awaiting approvals", readAwaitingApproval),
    openHumanStepEntry: readNullableInteger(thread, "open_human_step_entry"),
    servesParticipants: readBoolean(thread, "serves_participants"),
    waitingForSender: readIntegers(thread, "waiting_for_sender"),
    importedExample: decodeImportedExample(thread["imported_example"]),
    keptInputNotes: thread["kept_input_changes"] === undefined ? [] : readKeptInputNotes(thread["kept_input_changes"]),
  };
}

function decodeImportedExample(value: unknown): ImportedExample | null {
  if (value === undefined || value === null) return null;
  const example = readObject(value, "imported example");
  return {
    recordedAt: readString(example, "recorded_at"),
    model: readString(example, "model"),
    connectorVersion: readString(example, "connector_version"),
  };
}

export function decodeThreadSummaries(body: unknown): readonly ThreadSummary[] {
  return readArray(body, "Threads", (item) => threadSummaryOf(readThreadListing(item)));
}

/** The web app's names for a list line, whether it came over HTTP or the live socket. */
export function threadSummaryOf(listing: ThreadListing): ThreadSummary {
  return {
    threadId: listing.thread_id,
    projectId: listing.project_id,
    title: listing.title,
    subject: listing.subject ?? null,
    editedItem: listing.edited_item ?? null,
    parent: listing.parent,
    state: listing.state,
    host: listing.host,
    attachedConnector: listing.attached_connector ?? null,
    awaitingApprovals: listing.awaiting_approvals ?? [],
    lastEntryNumber: listing.last_entry_number,
    lastEntryAt: listing.last_entry_at,
    openTurn: listing.open_turn === null ? null : { turnId: listing.open_turn.turn_id, state: listing.open_turn.state, awaitingApproval: listing.open_turn.awaiting_approval === true, waitingForSlotSince: listing.open_turn.waiting_for_slot_since ?? null },
    openHumanStepEntry: listing.open_human_step_entry,
    lastTurnFailed: listing.last_turn_failed,
    workflowStepFailed: listing.workflow_step_failed,
    canSettleOrSnooze: listing.can_settle_or_snooze,
    createdAt: listing.created_at,
    latestTurnRequestedAt: listing.latest_turn_requested_at ?? null,
    latestTurnFinishedAt: listing.latest_turn_finished_at ?? null,
    latestPersonWrittenAt: listing.latest_person_written_at ?? null,
  };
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

export function decodeIncomingHostOffers(body: unknown): readonly IncomingHostOffer[] {
  return readArray(body, "host offers", (item) => {
    const offer = readObject(item, "host offer");
    return {
      ...decodeHostOffer(offer),
      projectId: readString(offer, "project_id"),
      threadTitle: readString(offer, "thread_title"),
      fromDisplayName: readString(offer, "from_display_name"),
      toDisplayName: readString(offer, "to_display_name"),
    };
  });
}

export function decodeHostOffers(body: unknown): readonly HostOffer[] {
  return readArray(body, "host offers", decodeHostOffer);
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
    executor: readOneOf(turn, "executor", TURN_EXECUTORS),
    stepKey: readNullableString(turn, "step_key"),
    requestEntry: readInteger(turn, "request_entry"),
    requestedAt: readString(turn, "requested_at"),
    awaitingApproval: turn["awaiting_approval"] === true,
    waitingForSlotSince: typeof turn["waiting_for_slot_since"] === "string" ? turn["waiting_for_slot_since"] : null,
  };
}

/** `workflow_run_skips`: step key → the step keys a run to it skips. */
function readStepLists(value: unknown): Readonly<Record<string, readonly string[]>> {
  const lists = readObject(value, "workflow_run_skips");
  return Object.fromEntries(Object.keys(lists).map((stepKey) => [stepKey, readArray(lists[stepKey], stepKey, (item) => readString({ item }, "item"))] as const));
}

function readStepProgress(value: unknown): Readonly<Record<string, StepProgressState>> {
  if (!isJsonObject(value)) {
    throw new JsonContractError('Expected "workflow_progress" to be a JSON object.');
  }
  return Object.fromEntries(
    Object.keys(value).map((stepKey) => [stepKey, readOneOf(value, stepKey, STEP_PROGRESS_STATES)] as const),
  );
}
