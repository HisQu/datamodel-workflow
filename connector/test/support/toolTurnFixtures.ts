import fs from "node:fs";
import path from "node:path";

import type { ToolConsentConfiguration } from "../../src/config/generated/connectorConfiguration.js";
import { turnInputDigest } from "../../src/protocol/canonicalJson.js";
import { newMessageId } from "../../src/protocol/identifiers.js";
import type { ServerMessageOfType, ToolModelIdentity, ToolRunRequest, ToolTurnStart } from "../../src/protocol/messages.js";
import { consentRequestOf, type ToolConsentCheck } from "../../src/tools/consent/toolConsent.js";
import { askedAgain, pendingApprovalOf } from "../../src/tools/consent/webAppAnswers.js";
import { gitBlobIdOf } from "../../src/tools/gitBlobId.js";
import { localModelSnapshot, toolLocalData } from "../../src/tools/localData.js";
import { fetchedModelRecord } from "../../src/tools/modelProvisioning.js";
import { fakeToolSource } from "./fixtures.js";

/** A `turn.start` of a tool turn. */
export type ToolTurnStartMessage = Omit<ServerMessageOfType<"turn.start">, "payload"> & { payload: ToolTurnStart };

const fictionalUnits = [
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
  readonly limits?: Partial<ToolRunRequest["limits"]>;
  readonly modelUse?: ToolRunRequest["model_use"];
  /** The embedding model the run names; left out of the request when not given. */
  readonly model?: ToolModelIdentity;
  readonly permissionProfile?: string;
  /** Adds a `workspace_file` input `report` naming this path. */
  readonly workspaceFile?: string;
  /** Declares the output with an upload of its `documents` field. */
  readonly uploadedOutput?: boolean;
  /** Appends this comment to the tool file: another version of the same tool. */
  readonly variant?: string;
  /** Changes the request after its digests are computed, as a tampered message would. */
  readonly tamper?: (request: ToolRunRequest) => ToolRunRequest;
}

let toolTurnCounter = 0;

/**
 * A valid tool turn running the scripted fake tool, with true digests: the tool file's Git
 * blob ID, each input's digest and the turn's input digest. One declared output,
 * `expanded` (`text_units`), as the seed's `expand_abbreviations`.
 */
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

export function toolTurnStartMessage(options: ToolTurnOptions = {}): ToolTurnStartMessage {
  toolTurnCounter += 1;
  const suffix = String(toolTurnCounter).padStart(12, "0");
  const text = options.variant === undefined ? fakeToolSource() : `${fakeToolSource()}\n// ${options.variant}\n`;
  const blobId = gitBlobIdOf(text, 40);
  const request: ToolRunRequest = {
    tool: { ref: `0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@${blobId}`, blob_id: blobId, name: "fake_tool", file_name: "fake_tool.mjs", text },
    runtime: "node",
    model_use: options.modelUse ?? "none",
    ...(options.model === undefined ? {} : { model: options.model }),
    parameters: { behaviour: options.behaviour ?? "expand", ...options.parameters },
    inputs: {
      units: { kind: "text_units", value: fictionalUnits, digest: turnInputDigest(fictionalUnits) },
      ...(options.workspaceFile === undefined
        ? {}
        : { report: { kind: "workspace_file", value: { path: options.workspaceFile }, digest: turnInputDigest({ path: options.workspaceFile }) } }),
    },
    outputs: {
      expanded: options.uploadedOutput === true
        ? { kind: "text_units", upload: { field: "documents", media_type: "application/x-ndjson", maximum_bytes: 2048 } }
        : { kind: "text_units" },
    },
    limits: { timeout_seconds: 30, memory_megabytes: 64, output_megabytes: 1, ...options.limits },
    run_digest: `sha256-jcs:${"ab".repeat(32)}`,
  };
  const payload: ToolTurnStart = {
    turn_id: `0192f0d0-8888-7000-8000-${suffix}`,
    attempt: 1,
    thread_id: "0192f0d0-3333-7000-8000-000000000003",
    project_id: "0192f0d0-4444-7000-8000-000000000004",
    request_entry_number: 12,
    based_on_entry_number: 11,
    step_key: "prepare_subject.expand",
    route: { kind: "tool_runtime", runtime: "node" },
    permission_profile: options.permissionProfile ?? "dmw_tools_only",
    tool: options.tamper?.(request) ?? request,
    input_digest: turnInputDigest(request),
  };
  return { protocol: "dmw-connector/1", message_id: newMessageId(), sent_at: new Date().toISOString(), in_reply_to: null, type: "turn.start", payload };
}

/** The PC owner's consent settings as the configuration's defaults give them, with the page off. */
export function consentSettings(overrides: Partial<ToolConsentConfiguration> = {}): ToolConsentConfiguration {
  return {
    page: { enabled: false, port: 0, open_browser: "never" },
    web_app_answers: "accepted",
    ...overrides,
  };
}

/** The gate's answer for a turn whose version waits for its owner, as the real gate builds it (TA-6). */
export function askingCheck(turn: ToolTurnStart, at: Date = new Date()): ToolConsentCheck {
  const { request, ask } = askedAgain(consentRequestOf(turn, null, at), undefined, turn, at);
  return { decision: "ask", pending: pendingApprovalOf(request, ask, "accepted") };
}
