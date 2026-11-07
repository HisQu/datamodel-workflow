import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { connectorToServerSchema } from "../../src/protocol/generated/connectorToServerSchema.js";
import { serverToConnectorSchema } from "../../src/protocol/generated/serverToConnectorSchema.js";
import { turnInputDigest } from "../../src/protocol/canonicalJson.js";
import { buildConnectorMessage } from "../../src/protocol/envelope.js";
import { higherProviderContact, isToolRunStart, type ConnectorToServerMessage, type ServerMessageOfType } from "../../src/protocol/messages.js";
import { createProblem } from "../../src/protocol/problems.js";
import {
  assertValidOutbound,
  checkInbound,
  checkOutbound,
  messageTypesOf,
  OutboundMessageInvalidError,
  parseInboundFrame,
} from "../../src/protocol/validation.js";
import { matchesGitBlobId } from "../../src/tools/gitBlobId.js";
import { sdkDigestOf } from "../../src/tools/sdkIdentity.js";
import { admitToolTurn } from "../../src/turns/toolTurnAdmission.js";
import { protocolExamplesDirectory, testConfiguration, testServerOrigin, turnStartMessage } from "../support/fixtures.js";

const inboundTypes = messageTypesOf(serverToConnectorSchema);
const outboundTypes = messageTypesOf(connectorToServerSchema);

// Spec: CQ-4, provider contact only rises: none < possible < confirmed.
it("raises provider contact without ever lowering it", () => {
  for (const [current, observed, expected] of [
    ["none", "none", "none"],
    ["none", "possible", "possible"],
    ["none", "confirmed", "confirmed"],
    ["possible", "none", "possible"],
    ["possible", "possible", "possible"],
    ["possible", "confirmed", "confirmed"],
    ["confirmed", "none", "confirmed"],
    ["confirmed", "possible", "confirmed"],
    ["confirmed", "confirmed", "confirmed"],
  ] as const) expect(higherProviderContact(current, observed)).toBe(expected);
});

function readExample(type: string): unknown {
  return JSON.parse(fs.readFileSync(path.join(protocolExamplesDirectory, `${type}.json`), "utf8"));
}

describe("the shared protocol examples (schema/connector-protocol/examples)", () => {
  it("cover every message type of both directions", () => {
    const exampleTypes = fs.readdirSync(protocolExamplesDirectory).map((name) => name.replace(/\.json$/, ""));
    for (const type of new Set([...inboundTypes, ...outboundTypes])) expect(exampleTypes).toContain(type);
  });

  it.each(inboundTypes)("server-to-connector %s validates and parses", (type) => {
    const example = readExample(type);
    expect(checkInbound(example)).toEqual([]);
    const frame = parseInboundFrame(JSON.stringify(example));
    expect(frame.kind).toBe("valid");
  });

  it.each(outboundTypes)("connector-to-server %s validates", (type) => {
    expect(checkOutbound(readExample(type))).toEqual([]);
  });

  it("turn.start carries the digest the connector computes (RFC 8785 form)", () => {
    const example = readExample("turn.start") as { payload: { input: unknown; input_digest: string } };
    expect(turnInputDigest(example.payload.input)).toBe(example.payload.input_digest);
  });

  it("the tool run examples (feature tool_runs/2) validate, their digests, blob ID and SDK digest are the ones the connector computes, and the start is admitted", () => {
    const start = readExample("turn.start.tool_run") as ServerMessageOfType<"turn.start">;
    const finished = readExample("turn.finished.tool_run") as { payload: { run_report: { runtime: { sdk_digest?: string } } } };
    expect(checkInbound(start)).toEqual([]);
    expect(checkOutbound(finished)).toEqual([]);
    const payload = start.payload;
    if (!isToolRunStart(payload)) throw new Error("The example is not a tool run.");
    expect(turnInputDigest(payload.run)).toBe(payload.input_digest);
    expect(matchesGitBlobId(payload.run.tool.text, payload.run.tool.blob_id)).toBe(true);
    expect(finished.payload.run_report.runtime.sdk_digest).toBe(sdkDigestOf(payload.run.sdk.files));
    const admission = admitToolTurn(payload, {
      configuration: testConfiguration(),
      serverOrigin: testServerOrigin,
      runtimeAvailable: () => true,
      runtimeFiles: () => ({ suffix: ".mjs", launcherNames: ["dmw_node_launcher.mjs"] }),
      consent: () => ({ decision: "run" }),
      runningToolRunCount: 0,
    });
    expect(admission).toEqual({ kind: "accept" });
  });
});

describe("inbound frames", () => {
  it("rejects a frame that is not a JSON object as unparsable", () => {
    expect(parseInboundFrame("not json").kind).toBe("unparsable");
    expect(parseInboundFrame("[1,2]").kind).toBe("unparsable");
  });

  it("reports an unknown type as unsupported, with its message ID", () => {
    const frame = parseInboundFrame(JSON.stringify({ ...turnStartMessage(), type: "turn.teleport" }));
    expect(frame).toMatchObject({ kind: "unsupported_type", type: "turn.teleport" });
  });

  it("reports a known type with a wrong payload as invalid", () => {
    const message = turnStartMessage();
    const frame = parseInboundFrame(JSON.stringify({ ...message, payload: { ...message.payload, attempt: 0 } }));
    expect(frame).toMatchObject({ kind: "invalid", type: "turn.start", messageId: message.message_id });
  });

  it("ignores fields it does not know (additive changes within a major version)", () => {
    const message = turnStartMessage();
    const frame = parseInboundFrame(JSON.stringify({ ...message, payload: { ...message.payload, future_field: 1 } }));
    expect(frame.kind).toBe("valid");
  });
});

describe("outbound messages", () => {
  it("built by the connector match the schema", () => {
    const aboutId = turnStartMessage().message_id;
    const rejected = buildConnectorMessage("turn.rejected", {
      turn_id: "0192f0d0-2222-7000-8000-000000000002",
      attempt: 1,
      retriable: true,
      problem: createProblem("connector_busy", "No free turn slot.", aboutId),
    }, aboutId);
    expect(checkOutbound(rejected)).toEqual([]);
    expect(rejected.payload.problem).toMatchObject({ status: 503, code: "connector_busy", request_id: aboutId });
  });
});

// Spec: connector-protocol.md, Versioning and features: the strict agent_account payloads (7 Nov 2026). Nothing but
// their fields can travel, so no sign-in address, code or path leaves this PC with them, and none arrives.
describe("the agent_account payloads forbid fields they do not carry", () => {
  const address = "https://provider.example.invalid/device?user_code=FICT-IONAL";

  it.each(["agent_account.started", "agent_account.changed"])("the connector refuses to send %s with a sign-in address", (type) => {
    const example = readExample(type) as ConnectorToServerMessage & { readonly payload: Record<string, unknown> };
    // Deliberately not a valid message: a bug in the runtime could build this one.
    const smuggled: unknown = { ...example, payload: { ...example.payload, sign_in_address: address } };
    expect(() => { assertValidOutbound(example); }).not.toThrow();
    expect(() => { assertValidOutbound(smuggled as ConnectorToServerMessage); }).toThrow(OutboundMessageInvalidError);
    expect(() => { assertValidOutbound(smuggled as ConnectorToServerMessage); }).not.toThrow(address);
  });

  // Spec: the reasons P1 owns (7 Nov 2026): `failed` always names one, no other state has one; the server refuses
  // a mismatch, so the connector does not send one.
  it.each([
    ["failed", undefined],
    ["checking", "login_failed"],
  ] as const)("the connector refuses to send agent_account.changed in %s with failure %s", (state, failure) => {
    const example = readExample("agent_account.changed") as { readonly payload: { readonly operation_id: string } };
    const matching = buildConnectorMessage("agent_account.changed", { operation_id: example.payload.operation_id, state: "failed", failure: "login_failed" });
    const mismatched = buildConnectorMessage("agent_account.changed", {
      operation_id: example.payload.operation_id,
      state,
      ...(failure === undefined ? {} : { failure }),
    });
    expect(() => { assertValidOutbound(matching); }).not.toThrow();
    expect(() => { assertValidOutbound(mismatched); }).toThrow(OutboundMessageInvalidError);
  });

  it("a start that carries a local path is invalid on arrival", () => {
    const example = readExample("agent_account.start") as { readonly payload: Record<string, unknown> };
    const frame = parseInboundFrame(JSON.stringify({ ...example, payload: { ...example.payload, executable: "C:/fictional/agent.exe" } }));
    expect(frame.kind).toBe("invalid");
  });
});

// Spec: connector.md CN-14. A heartbeat counts the agent slots free now, and says `null` where the PC owner set no limit.
describe("a heartbeat's free agent slots", () => {
  it("is a count, or null for no limit, and never below zero", () => {
    const heartbeat = (free: number | null) => buildConnectorMessage("heartbeat", { running_turn_ids: [], free_turn_slots: free });
    expect(checkOutbound(heartbeat(null))).toEqual([]);
    expect(checkOutbound(heartbeat(0))).toEqual([]);
    expect(checkOutbound(heartbeat(-1))).not.toEqual([]);
  });
});
