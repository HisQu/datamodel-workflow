import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { parse as parseToml } from "smol-toml";

import type { ToolConsentConfiguration } from "../../src/config/generated/connectorConfiguration.js";
import { turnInputDigest } from "../../src/protocol/canonicalJson.js";
import { newMessageId } from "../../src/protocol/identifiers.js";
import type { FileSetReference, ServerMessageOfType, ToolModelIdentity, ToolRun, ToolRunStart } from "../../src/protocol/messages.js";
import { consentRequestOf, type ToolConsentCheck } from "../../src/tools/consent/toolConsent.js";
import { askedAgain, pendingApprovalOf } from "../../src/tools/consent/webAppAnswers.js";
import { gitBlobIdOf } from "../../src/tools/gitBlobId.js";
import { localModelSnapshot, toolLocalData } from "../../src/tools/localData.js";
import { fetchedModelRecord } from "../../src/tools/modelProvisioning.js";
import type { SdkFile } from "../../src/tools/runFolder.js";
import { fakeToolSource } from "./fixtures.js";

/** A `turn.start` of a tool run. */
export type ToolTurnStartMessage = Omit<ServerMessageOfType<"turn.start">, "payload"> & { payload: ToolRunStart };

/** The server's own SDK folder: the tests run tools on the SDK it sends, never a copy that drifts. */
const serverSdkFolder = fileURLToPath(new URL("../../../server/src/dmw/threads/tool_runs/sdk/", import.meta.url));

/** The SDK the server sends for a runtime: the lock's current version and its files with that suffix. */
export function serverSdk(suffix: ".mjs" | ".py"): { readonly version: string; readonly files: readonly SdkFile[] } {
  const lock = parseToml(fs.readFileSync(path.join(serverSdkFolder, "tool-sdk.lock.toml"), "utf8")) as { current: string; versions: Record<string, Record<string, string>> };
  const names = Object.keys(lock.versions[lock.current] ?? {}).filter((name) => name.endsWith(suffix)).sort();
  return { version: lock.current, files: names.map((name) => ({ name, text: fs.readFileSync(path.join(serverSdkFolder, name), "utf8") })) };
}

export const fictionalUnits = [
  {
    unit: "0192f0d0-6666-7000-8000-000000000006@1111111111111111111111111111111111111111#head",
    text: "Gerold Erdacht, Mönch in Kl. Sonstwo.",
    text_sha256: "sha256:a48a41a048c3fff0e58d260c4d55a27737d8e53b0b32e52695607b7c63e32487",
    source_map: [],
  },
];

export interface ToolTurnOptions {
  readonly behaviour?: string;
  readonly parameters?: Record<string, unknown>;
  readonly limits?: Partial<ToolRun["limits"]>;
  readonly modelUse?: ToolRun["model_use"];
  /** The embedding model the run names; left out of the run when not given. */
  readonly model?: ToolModelIdentity;
  readonly permissionProfile?: string;
  /** Adds a workspace file input `report` naming this path. */
  readonly workspaceFile?: string;
  /** Declares the output with an upload of its `documents` field. */
  readonly uploadedOutput?: boolean;
  /** Appends this comment to the tool file: another version of the same tool. */
  readonly variant?: string;
  /** File set inputs, by name: each a frozen descriptor the request names, staged from `fileRead`. */
  readonly fileSets?: Readonly<Record<string, { readonly reference: FileSetReference; readonly value: unknown }>>;
  readonly fileRead?: { readonly url: string; readonly token: string };
  /** Another SDK than the server's (its files, same version). */
  readonly sdkFiles?: readonly SdkFile[];
  /** The PC owner's tool approval setting in the web app; by default the app asks. */
  readonly approval?: "automatic" | "ask_in_app";
  /** Changes the run after its digest is computed, as a tampered message would. */
  readonly tamper?: (run: ToolRun) => ToolRun;
}

let toolTurnCounter = 0;

/** A model a fetch put on this PC earlier: its snapshot folder and the record of the finished fetch. */
export function modelFetchedEarlier(dataDirectory: string, model: ToolModelIdentity): void {
  const localData = toolLocalData(dataDirectory);
  fs.mkdirSync(localModelSnapshot(localData, model), { recursive: true });
  const record = fetchedModelRecord(localData, model);
  fs.mkdirSync(path.dirname(record), { recursive: true });
  fs.writeFileSync(record, "");
}

/** A fictional local embedding model, as an embedding tool's header names it. */
export const fictionalLocalModel: ToolModelIdentity = {
  location: "local",
  id: "example-org/fictional-embedder",
  revision: "0123456789abcdef0123456789abcdef01234567",
  dimension: 8,
};

/**
 * A valid tool run of the scripted fake tool, as the server sends it (`tool_runs/2`): the tool
 * file with its true Git blob ID, the server's Node SDK, a `request.json` in the SDK's format,
 * and the run's true input digest. One declared output, `expanded`, as the seed's
 * `expand_abbreviations`.
 */
export function toolTurnStartMessage(options: ToolTurnOptions = {}): ToolTurnStartMessage {
  toolTurnCounter += 1;
  const suffix = String(toolTurnCounter).padStart(12, "0");
  const text = options.variant === undefined ? fakeToolSource() : `${fakeToolSource()}\n// ${options.variant}\n`;
  const blobId = gitBlobIdOf(text, 40);
  const ref = `0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@${blobId}`;
  const sdk = serverSdk(".mjs");
  const fileSets = options.fileSets ?? {};
  const request = {
    format: "dmw-tool-request/2",
    tool: { name: "fake_tool", ref },
    parameters: { behaviour: options.behaviour ?? "expand", ...options.parameters },
    inputs: {
      units: { value: fictionalUnits },
      ...(options.workspaceFile === undefined ? {} : { report: { value: { path: options.workspaceFile }, workspace_file: true } }),
      ...Object.fromEntries(Object.entries(fileSets).map(([name, set]) => [name, { value: set.value, files: true }])),
    },
    model: options.model ?? null,
  };
  const run: ToolRun = {
    tool: { ref, blob_id: blobId, name: "fake_tool", file_name: "fake_tool.mjs", text },
    runtime: "node",
    model_use: options.modelUse ?? "none",
    ...(options.model === undefined ? {} : { model: options.model }),
    limits: { timeout_seconds: 30, memory_megabytes: 64, output_megabytes: 1, ...options.limits },
    run_digest: `sha256-jcs:${"ab".repeat(32)}`,
    outputs: {
      expanded: options.uploadedOutput === true ? { upload: { field: "documents", media_type: "application/x-ndjson", maximum_bytes: 2048 } } : {},
    },
    // The schema's bounds (1 to 8 files) give a tuple type; the server's SDK has one file.
    sdk: { version: sdk.version, files: (options.sdkFiles ?? sdk.files).map((file) => ({ name: file.name, text: file.text })) as ToolRun["sdk"]["files"] },
    request: { text: JSON.stringify(request) },
    workspace_files: options.workspaceFile === undefined ? {} : { report: options.workspaceFile },
    file_sets: Object.fromEntries(Object.entries(fileSets).map(([name, set]) => [name, set.reference])),
  };
  const payload: ToolRunStart = {
    turn_id: `0192f0d0-8888-7000-8000-${suffix}`,
    attempt: 1,
    thread_id: "0192f0d0-3333-7000-8000-000000000003",
    project_id: "0192f0d0-4444-7000-8000-000000000004",
    request_entry_number: 12,
    based_on_entry_number: 11,
    step_key: "prepare_subject.expand",
    route: { kind: "tool_runtime", runtime: "node" },
    permission_profile: options.permissionProfile ?? "dmw_tools_only",
    run: options.tamper?.(run) ?? run,
    input_digest: turnInputDigest(run),
    approval: options.approval ?? "ask_in_app",
    ...(options.fileRead === undefined ? {} : { file_read: options.fileRead }),
  };
  return { protocol: "dmw-connector/1", message_id: newMessageId(), sent_at: new Date().toISOString(), in_reply_to: null, type: "turn.start", payload };
}

/** The PC owner's consent settings as the configuration's defaults give them, with the page off. */
export function consentSettings(overrides: Partial<ToolConsentConfiguration> = {}): ToolConsentConfiguration {
  return {
    page: { enabled: false, port: 0, open_browser: "never" },
    ...overrides,
  };
}

/** The gate's answer for a turn whose version waits for its owner, as the real gate builds it (TA-6). */
export function askingCheck(turn: ToolRunStart, at: Date = new Date()): ToolConsentCheck {
  const { request, ask } = askedAgain(consentRequestOf(turn, null, at), undefined, turn, at);
  return { decision: "ask", pending: pendingApprovalOf(request, ask) };
}
