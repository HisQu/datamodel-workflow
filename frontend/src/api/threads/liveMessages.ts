import { Ajv2020, type ValidateFunction } from "ajv/dist/2020";
import addFormats from "ajv-formats";
import { browserToServerSchema } from "../generated/threadLive/browserToServerSchema";
import { serverToBrowserSchema } from "../generated/threadLive/serverToBrowserSchema";
import type {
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
  AnnotationSet,
  ApiKeyRoute,
  Author,
  ChangeSetResult,
  EntriesMessage,
  EntryPayload,
  ForkOfferedPayload,
  ForkOriginPayload,
  HostChangedPayload,
  HostingChangedPayload,
  HumanInputPayload,
  HumanStepRequestedPayload,
  ListedOpenTurn,
  LiveErrorMessage,
  LocalToolCall,
  Mention,
  MessageDeltaEvent,
  MessagePayload,
  OpenTurnState,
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

const SERVER_TO_BROWSER_ID = "urn:dmw:schema:thread-live:1:server-to-browser";

const ajv = new Ajv2020({ allErrors: false, strict: false, validateFormats: true });
addFormats(ajv);
ajv.addSchema(serverToBrowserSchema);
ajv.addSchema(browserToServerSchema);

function compiled(reference: string): ValidateFunction {
  const validate = ajv.getSchema(reference);
  if (validate === undefined) {
    throw new Error(`No live schema ${reference}.`);
  }
  return validate;
}

const validateServerMessage = compiled(SERVER_TO_BROWSER_ID);
const validateEntry = compiled(`${SERVER_TO_BROWSER_ID}#/$defs/ThreadEntry`);
const validateSettings = compiled(`${SERVER_TO_BROWSER_ID}#/$defs/ThreadSettings`);
const validateBindings = compiled(`${SERVER_TO_BROWSER_ID}#/$defs/ThreadBindings`);
const validateListing = compiled(`${SERVER_TO_BROWSER_ID}#/$defs/ThreadListing`);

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
