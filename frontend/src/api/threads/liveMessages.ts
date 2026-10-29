import type { ValidateFunction } from "ajv";
import { validateServerMessage, validateEntry, validateSettings, validateBindings, validateListing, validatePendingToolApproval } from "../generated/threadLive/validators.mjs";
import type {
  AwaitingApproval,
  PendingToolApproval,
  ServerToBrowserMessage,
  ThreadBindings,
  ThreadEntry,
  ThreadListing,
  ThreadSettings,
} from "../generated/threadLive/serverToBrowser";
import { JsonContractError } from "../http/jsonDecoding";

/**
 * The browser live messages (threads.md T-15, T-17), typed from `schema/thread-live/`
 * (`npm run live:generate`) and checked against the same schema at run time, so no message
 * shape is written by hand. Entries read over HTTP are the same model and are checked by
 * the same schema (`server/src/dmw/api/routes/threads/bodies.py`).
 */
export type {
  AgentRoute,
  AwaitingApproval,
  AnnotationSet,
  ApiKeyRoute,
  Author,
  ChangeSetResult,
  EntriesMessage,
  EntryMention,
  EntryPayload,
  ForkOfferedPayload,
  ForkOriginPayload,
  HostChangedPayload,
  HostingChangedPayload,
  HumanInputPayload,
  HumanStepRequestedPayload,
  InstanceDataSet,
  ListedOpenTurn,
  LiveErrorMessage,
  LocalToolCall,
  Mention,
  MessageDeltaEvent,
  MessagePayload,
  OpenTurnState,
  OutcomeNoticePayload,
  PendingToolApproval,
  PlanEntry,
  PlanEvent,
  ProblemPayload,
  ResyncRequired,
  ServerToBrowserMessage,
  SettingsChangedPayload,
  StepOutputPayload,
  StructuredOutput,
  ThreadBindings,
  ThreadEntry,
  ThreadListedMessage,
  ThreadListing,
  ThreadListMessage,
  ThreadSettings,
  ThreadStartedPayload,
  ThreadStateMessage,
  ToolCallEvent,
  ToolCallPayload,
  ToolCallSnapshot,
  ToolRunPlan,
  ToolRuntimeUsed,
  ToolTurnFinishedPayload,
  ToolTurnRequestedPayload,
  ToolValue,
  ToolValueOutput,
  TurnFinishedPayload,
  TurnProgressMessage,
  TurnRequestedPayload,
  TurnSnapshotMessage,
  TurnUsage,
  UsageTotals,
  VersionsUsed,
  WorkflowEventPayload,
} from "../generated/threadLive/serverToBrowser";
export type { BrowserToServerMessage } from "../generated/threadLive/browserToServer";

/** The kind of an entry's payload: `message`, `turn_requested`, … */
export type EntryKind = ThreadEntry["payload"]["kind"];

function violation(validate: ValidateFunction, context: string): JsonContractError {
  const first = validate.errors?.[0];
  const where = first === undefined || first.instancePath === "" ? "/" : first.instancePath;
  return new JsonContractError(`${context} breaks the live schema at ${where}: ${first?.message ?? "invalid"}.`);
}

/** Parse one text frame of the live socket. Throws `JsonContractError` for anything else. */
export function parseServerMessage(text: string): ServerToBrowserMessage {
  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    throw new JsonContractError("A live message is not JSON.");
  }
  if (!validateServerMessage(value)) {
    throw violation(validateServerMessage, "A live message");
  }
  // Checked against the schema the type is generated from.
  return value as ServerToBrowserMessage;
}

/** One Thread entry, as `GET /threads/{id}/entries` returns it. */
export function readThreadEntry(value: unknown): ThreadEntry {
  if (!validateEntry(value)) {
    throw violation(validateEntry, "A Thread entry");
  }
  // Checked against the schema the type is generated from.
  return value as ThreadEntry;
}

/** A Thread's settings in an HTTP response: module C's own model, as in the live schema. */
/** A turn waiting for its tool's approval, with the request the host's connector holds (connector.md TA-6). */
export function readAwaitingApproval(value: unknown): AwaitingApproval {
  const { turn_id: turnId, pending_approval: pending } = (value ?? {}) as { turn_id?: unknown; pending_approval?: unknown };
  if (typeof turnId !== "string") throw new JsonContractError("A waiting approval names no turn.");
  if (pending == null) return { turn_id: turnId, pending_approval: null };
  if (!validatePendingToolApproval(pending)) throw violation(validatePendingToolApproval, "waiting tool approval");
  // Checked against the schema the type is generated from.
  return { turn_id: turnId, pending_approval: pending as PendingToolApproval };
}

export function readThreadSettings(value: unknown): ThreadSettings {
  if (!validateSettings(value)) {
    throw violation(validateSettings, "Thread settings");
  }
  // Checked against the schema the type is generated from.
  return value as ThreadSettings;
}

export function readThreadBindings(value: unknown): ThreadBindings {
  if (!validateBindings(value)) {
    throw violation(validateBindings, "Thread bindings");
  }
  // Checked against the schema the type is generated from.
  return value as ThreadBindings;
}

/** One line of the Thread list, as `GET /projects/{p}/threads` and the live socket send it. */
export function readThreadListing(value: unknown): ThreadListing {
  if (!validateListing(value)) {
    throw violation(validateListing, "A Thread list line");
  }
  // Checked against the schema the type is generated from.
  return value as ThreadListing;
}
