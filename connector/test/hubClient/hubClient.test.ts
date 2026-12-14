import fs from "node:fs";
import path from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { backoffDelayMilliseconds } from "../../src/timing/backoff.js";
import { HubClient, type HubSessionDelegate } from "../../src/hubClient/hubClient.js";
import { openWebSocket } from "../../src/hubClient/hubSocket.js";
import { DeviceIdentity } from "../../src/identity/deviceIdentity.js";
import { silentLogger } from "../../src/logging/logger.js";
import type { ConnectorPayloadOfType, ServerToConnectorMessage } from "../../src/protocol/messages.js";
import { FakeHubServer } from "../fakes/fakeHubServer.js";
import { eventually, protocolExamplesDirectory } from "../support/fixtures.js";
import { hubConnectionStateMachine } from "../../src/hubClient/connectionStates.js";
import { IllegalStateTransitionError } from "../../src/stateMachine/stateMachine.js";

const connectorId = "0192f0d0-6666-7000-8000-000000000006";
const exampleHello = (JSON.parse(fs.readFileSync(path.join(protocolExamplesDirectory, "connector.hello.json"), "utf8")) as {
  payload: ConnectorPayloadOfType<"connector.hello">;
}).payload;

interface RecordingDelegate extends HubSessionDelegate {
  readonly handled: ServerToConnectorMessage[];
  resends: number;
  pendingResultTurnIds: string[];
}

function recordingDelegate(): RecordingDelegate {
  const delegate: RecordingDelegate = {
    handled: [],
    resends: 0,
    pendingResultTurnIds: [],
    hello: () => ({ ...exampleHello, running_turns: [], live_agent_sessions: [], pending_result_turn_ids: [...delegate.pendingResultTurnIds] }),
    heartbeat: () => ({ running_turn_ids: [], free_turn_slots: 2 }),
    resendPendingResults: () => { delegate.resends += 1; },
    handle: (message) => { delegate.handled.push(message); },
  };
  return delegate;
}

const servers: FakeHubServer[] = [];
const hubs: HubClient[] = [];

async function setUp(options: { challengeOrigin?: string; features?: readonly string[]; underTray?: boolean } = {}) {
  const identity = DeviceIdentity.generate();
  const { underTray, ...serverOptions } = options;
  const server = new FakeHubServer({ connectorId, publicKeyBase64Url: identity.publicKeyBase64Url(), ...serverOptions });
  servers.push(server);
  const hub = new HubClient({
    origin: parseServerOrigin(await server.origin()),
    connectorId,
    identity,
    connectorVersion: "0.0.0-test",
    maximumFrameBytes: 4194304,
    resultResendMilliseconds: 60_000,
    reconnectInitialDelayMilliseconds: 20,
    reconnectMaximumDelayMilliseconds: 100,
    openSocket: openWebSocket,
    logger: silentLogger,
    ...(underTray === undefined ? {} : { underTray }),
  });
  hubs.push(hub);
  const delegate = recordingDelegate();
  return { server, hub, delegate };
}

afterEach(async () => {
  for (const hub of hubs.splice(0)) hub.stop();
  for (const server of servers.splice(0)) await server.stop();
});

describe("the hub client against a scripted server", () => {
  it("authenticates by signing the challenge, says hello and resends pending results after the ack", async () => {
    const { server, hub, delegate } = await setUp();
    delegate.pendingResultTurnIds = ["0192f0d0-2222-7000-8000-000000000002"];
    hub.start(delegate);
    await eventually(() => hub.connectionState === "ready");
    expect(server.authenticatedConnections).toEqual([1]);
    const [response] = server.messagesOfType("auth.response");
    expect(response?.payload).toMatchObject({ connector_id: connectorId, protocol_versions: [1], connector_version: "0.0.0-test" });
    expect(server.messagesOfType("connector.hello")[0]?.payload["pending_result_turn_ids"]).toEqual(["0192f0d0-2222-7000-8000-000000000002"]);
    expect(delegate.resends).toBe(1);
  });

  it("knows which listed features the server agreed to, from its welcome", async () => {
    const { server, hub, delegate } = await setUp({ features: ["agent_session_eviction/1", "keychain"] });
    expect(hub.agrees("agent_session_eviction/1")).toBe(false);
    hub.start(delegate);
    await eventually(() => hub.connectionState === "ready");
    expect(server.messagesOfType("auth.response")[0]?.payload["features"]).toContain("agent_session_eviction/1");
    expect(hub.agrees("agent_session_eviction/1")).toBe(true);
    // Agreed only to what both list: this connector does not speak `keychain`.
    expect(hub.agrees("keychain")).toBe(false);
  });

  // Spec: connector.md TA-3 (Sol round 1, F1): the server sends a Run's permission mode only to a connector that lists
  // `run_permission_modes/1`; without it every turn would run on Auto, whatever the Run chose.
  it("lists that it applies each Run's permission mode", async () => {
    const { server, hub, delegate } = await setUp({ features: ["run_permission_modes/1"] });
    hub.start(delegate);
    await eventually(() => hub.connectionState === "ready");
    expect(server.messagesOfType("auth.response")[0]?.payload["features"]).toContain("run_permission_modes/1");
    expect(hub.agrees("run_permission_modes/1")).toBe(true);
  });

  it("offers the owner's Update (updates/1) only when a tray runs it, which alone can install one (F159)", async () => {
    const withoutTray = await setUp({ features: ["updates/1"] });
    withoutTray.hub.start(withoutTray.delegate);
    const underTray = await setUp({ features: ["updates/1"], underTray: true });
    underTray.hub.start(underTray.delegate);
    await eventually(() => withoutTray.hub.connectionState === "ready" && underTray.hub.connectionState === "ready");
    expect(withoutTray.server.messagesOfType("auth.response")[0]?.payload["features"]).not.toContain("updates/1");
    expect(withoutTray.hub.agrees("updates/1")).toBe(false);
    expect(underTray.server.messagesOfType("auth.response")[0]?.payload["features"]).toContain("updates/1");
    expect(underTray.hub.agrees("updates/1")).toBe(true);
  });

  it("reconnects after a lost connection, authenticates again and rebuilds state from a new hello", async () => {
    const { server, hub, delegate } = await setUp();
    const states: string[] = [];
    hub.onStateChange((state) => states.push(state));
    hub.start(delegate);
    await eventually(() => hub.connectionState === "ready");
    delegate.pendingResultTurnIds = ["0192f0d0-2222-7000-8000-000000000003"];
    server.dropConnection();
    await eventually(() => server.authenticatedConnections.length === 2 && hub.connectionState === "ready");
    expect(states).toEqual(["connecting", "authenticating", "greeting", "ready", "backing_off", "connecting", "authenticating", "greeting", "ready"]);
    const hellos = server.messagesOfType("connector.hello");
    expect(hellos.map((hello) => hello.connection)).toEqual([1, 2]);
    expect(hellos[1]?.payload["pending_result_turn_ids"]).toEqual(["0192f0d0-2222-7000-8000-000000000003"]);
    expect(delegate.resends).toBe(2);
  });

  // ADR-0046 D-5: the connector switches an agent's program only for a server that agreed to agent_programs/1.
  it("hands over the switch to the tested program only where the server agreed to it", async () => {
    for (const [features, handled] of [[["agent_programs/1"], ["agent_program.use_tested", "turn.cancel"]], [[], ["turn.cancel"]]] as const) {
      const { server, hub, delegate } = await setUp({ features });
      hub.start(delegate);
      await eventually(() => hub.connectionState === "ready");
      server.send("agent_program.use_tested", { agent_id: "claude-code" });
      server.send("turn.cancel", { turn_id: "0192f0d0-2222-7000-8000-000000000002", reason: "participant" });
      await eventually(() => delegate.handled.some((message) => message.type === "turn.cancel"));
      expect(delegate.handled.map((message) => message.type)).toEqual(handled);
    }
  });

  it("hands turn messages and the person's requests to the connector and answers an unknown type without closing", async () => {
    const { server, hub, delegate } = await setUp();
    hub.start(delegate);
    await eventually(() => hub.connectionState === "ready");
    server.send("turn.cancel", { turn_id: "0192f0d0-2222-7000-8000-000000000002", reason: "participant" });
    server.send("agent_sign_in.start", { agent_id: "claude-code" });
    server.send("tool_approval.answer", {
      request_id: "0192f0d0-6666-7000-8000-000000000060",
      turn_id: "0192f0d0-2222-7000-8000-000000000032",
      tool_ref: `0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@${"d7".repeat(20)}`,
      input_digest: `sha256-jcs:${"64".repeat(32)}`,
      answer: "approved",
      answered_by: "0192f0d0-7777-7000-8000-000000000007",
    });
    server.send("update.install", {});
    server.send("turn.teleport", {});
    await eventually(() => delegate.handled.length === 4 && server.messagesOfType("error").length === 1);
    expect(delegate.handled.map((message) => message.type)).toEqual(["turn.cancel", "agent_sign_in.start", "tool_approval.answer", "update.install"]);
    // The account the server paired it with, which a relayed answer must come from (TA-6).
    expect(hub.pairedUserId).toBe("0192f0d0-7777-7000-8000-000000000007");
    expect(server.messagesOfType("error")[0]?.payload["problem"]).toMatchObject({ code: "message_type_unsupported" });
    expect(hub.connectionState).toBe("ready");
  });

  it("stops for good when the device is revoked", async () => {
    const { server, hub, delegate } = await setUp();
    hub.start(delegate);
    await eventually(() => hub.connectionState === "ready");
    server.send("connector.revoked", {});
    server.close(4403);
    await expect(hub.stopped()).resolves.toBe("revoked");
    await new Promise((resolve) => setTimeout(resolve, 150));
    expect(server.connections).toBe(1);
  });

  it("stops when it is replaced by another process with the same identity", async () => {
    const { server, hub, delegate } = await setUp();
    hub.start(delegate);
    await eventually(() => hub.connectionState === "ready");
    server.close(4409);
    await expect(hub.stopped()).resolves.toBe("replaced");
  });

  it("refuses a challenge that names another origin, signing nothing", async () => {
    const { server, hub, delegate } = await setUp({ challengeOrigin: "https://elsewhere.example.invalid" });
    hub.start(delegate);
    await expect(hub.stopped()).resolves.toBe("challenge_origin_mismatch");
    expect(server.messagesOfType("auth.response")).toEqual([]);
  });
});

describe("reconnect back-off and connection states", () => {
  it("doubles from the initial delay up to the maximum, with jitter in the upper half", () => {
    const delays = [0, 1, 2, 3, 10].map((attempt) => backoffDelayMilliseconds(attempt, 1000, 60_000, () => 1));
    expect(delays).toEqual([1000, 2000, 4000, 8000, 60_000]);
    expect(backoffDelayMilliseconds(3, 1000, 60_000, () => 0)).toBe(4000);
  });

  it("has no way back from stopped", () => {
    expect(() => hubConnectionStateMachine.assertTransition("stopped", "connecting")).toThrow(IllegalStateTransitionError);
    expect(() => hubConnectionStateMachine.assertTransition("authenticating", "ready")).toThrow(IllegalStateTransitionError);
  });
});
