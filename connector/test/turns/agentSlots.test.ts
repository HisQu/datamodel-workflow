import path from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import type { AgentObservations } from "../../src/capabilities/agentObservations.js";
import { TurnJournal } from "../../src/journal/turnJournal.js";
import { silentLogger } from "../../src/logging/logger.js";
import type { ConnectorToServerMessage, ServerMessageOfType } from "../../src/protocol/messages.js";
import { checkOutbound } from "../../src/protocol/validation.js";
import { AcpSessionRegistry } from "../../src/routes/acp/acpSessionRegistry.js";
import { AcpTurnRoute } from "../../src/routes/acp/acpTurnRoute.js";
import type { TurnRoute } from "../../src/routes/turnRoute.js";
import { NodeToolRuntime } from "../../src/tools/node/nodeToolRuntime.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import { TurnRunner } from "../../src/turns/turnRunner.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";
import { eventually, required, temporaryDirectory, testConfiguration, testRunBoxes, testServerOrigin, turnStartMessage, useFakeAgent, type AgentTurnStartMessage } from "../support/fixtures.js";

const noObservations: AgentObservations = {
  observeSession: () => undefined,
  beginLoginCheck: () => ({ observe: () => undefined }),
  observeStatus: () => undefined,
  observeAgentVersion: () => undefined,
  observeContextWindow: () => undefined,
  discoveredProgram: () => null,
};

/**
 * One connector with the scripted fake agent and two agents at once unless `agentsAtOnce` says
 * otherwise (X-2, CN-14): as the runtime wires it, with the real ACP route and session registry.
 * The fake agent answers no prompt until the turn is cancelled, so a session is busy until then.
 * `evictionAgreed`: the server agreed to `agent_session_eviction/1`.
 */
function setUp({ evictionAgreed = true, agentsAtOnce = "2", apiKeyRoute = null as TurnRoute | null } = {}) {
  useFakeAgent("honour_cancel");
  const directory = temporaryDirectory("agent-slots");
  const configuration = testConfiguration(`agents_at_once = ${agentsAtOnce}`);
  const sent: ConnectorToServerMessage[] = [];
  let runner: TurnRunner | null = null;
  const registry = new AcpSessionRegistry((key, reason) => runner?.reportSessionClosed(key, reason), configuration.limits, () => evictionAgreed);
  const journal = TurnJournal.open(path.join(directory, "journal.json"));
  const route = new AcpTurnRoute({
    configuration,
    dataDirectory: path.join(directory, "data"),
    connectorVersion: "0.0.0-test",
    mcpBridge: { command: process.execPath, args: ["bridge.js", "mcp-bridge"] },
    skillServerKeys: new InMemorySecretStore(),
    registry,
    agentSessions: journal,
    agentObservations: noObservations,
    logger: silentLogger,
  });
  runner = new TurnRunner({
    configuration,
    serverOrigin: testServerOrigin,
    toolConsent: { check: () => ({ decision: "run" }) },
    journal,
    routes: { agent: route, apiKey: apiKeyRoute ?? route },
    sessions: registry,
    agentIsReady: () => true,
    agentSlots: registry,
    reportsModelDownload: () => true,
    outbound: { send: (message) => sent.push(message) },
    runBoxes: testRunBoxes(path.join(directory, "data")),
    logger: silentLogger,
    tools: new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: path.join(directory, "tools"), runtimes: [new NodeToolRuntime()], stderrLogBytes: 0, logger: silentLogger }),
  });
  const turnRunner = runner;
  const ofType = <T extends ConnectorToServerMessage["type"]>(type: T) =>
    sent.filter((message): message is Extract<ConnectorToServerMessage, { type: T }> => message.type === type);
  const answerTo = (start: AgentTurnStartMessage) =>
    sent.find((message) => (message.type === "turn.accepted" || message.type === "turn.rejected") && message.payload.turn_id === start.payload.turn_id && message.payload.attempt === start.payload.attempt);
  /** A Thread's first agent turn: a new session under its own key. */
  const freshTurn = (thread: number, attempt = 1) =>
    turnStartMessage({
      thread_id: `0192f0d0-3333-7000-8000-00000000000${String(thread)}`,
      agent_session: { mode: "fresh", key: `0192f0d0-5555-7000-8000-0000000a000${String(thread)}` },
      attempt,
    });
  const cancel = (start: AgentTurnStartMessage): ServerMessageOfType<"turn.cancel"> => ({ ...start, type: "turn.cancel", payload: { turn_id: start.payload.turn_id, reason: "participant" } });
  const finished = (start: AgentTurnStartMessage) => ofType("turn.finished").find((message) => message.payload.turn_id === start.payload.turn_id);
  /** Runs a turn to its end: accepted, then cancelled, so its session stays open and idle. */
  const runToIdle = async (start: AgentTurnStartMessage) => {
    turnRunner.handleTurnStart(start);
    expect(answerTo(start)?.type).toBe("turn.accepted");
    await eventually(() => registry.find(start.payload.agent_session.key)?.busy === true);
    turnRunner.handleTurnCancel(cancel(start));
    await eventually(() => finished(start) !== undefined);
    await eventually(() => registry.find(start.payload.agent_session.key)?.busy === false);
  };
  /** As the connector stops: its turns first, then every session (connectorRuntime.ts). */
  const stop = async () => {
    await turnRunner.stopAll();
    await registry.closeAll();
  };
  return { runner: turnRunner, registry, limits: configuration.limits, sent, ofType, answerTo, freshTurn, cancel, finished, runToIdle, stop };
}

let cleanUp: (() => Promise<void>) | null = null;
afterEach(async () => {
  await cleanUp?.();
  cleanUp = null;
});

describe("agent process slots (X-2)", () => {
  it("gives an idle session's slot to a new Thread, the least recently used first, and the server is told", async () => {
    const test = setUp();
    cleanUp = test.stop;
    const first = test.freshTurn(1);
    const second = test.freshTurn(2);
    await test.runToIdle(first);
    await test.runToIdle(second);
    expect(test.registry.processCount).toBe(2);

    // Both slots are held by idle sessions: the third Thread's turn runs, in Thread 1's slot.
    const third = test.freshTurn(3);
    let mostProcesses = 0;
    const sampler = setInterval(() => { mostProcesses = Math.max(mostProcesses, test.registry.processCount); }, 2);
    test.runner.handleTurnStart(third);
    expect(test.answerTo(third)?.type).toBe("turn.accepted");
    await eventually(() => test.registry.find(third.payload.agent_session.key)?.busy === true);
    clearInterval(sampler);
    // The new adapter started only once the one giving way had ended.
    expect(mostProcesses).toBe(2);
    expect(test.ofType("agent_session.closed").map((message) => message.payload)).toEqual([
      { session_key: first.payload.agent_session.key, reason: "evicted" },
    ]);
    expect(test.registry.find(first.payload.agent_session.key)).toBeUndefined();
    expect(test.registry.find(second.payload.agent_session.key)?.busy).toBe(false);
    expect(test.registry.processCount).toBe(2);

    // Thread 1 comes back to a session the PC no longer has: refused unpaid, so the server
    // asks again as `fresh` with its preamble (T-5).
    const back = turnStartMessage({ thread_id: first.payload.thread_id, agent_session: { mode: "continue", key: first.payload.agent_session.key }, mcp: null });
    test.runner.handleTurnStart(back);
    expect(test.answerTo(back)).toMatchObject({ type: "turn.rejected", payload: { retriable: false, problem: { code: "agent_session_unavailable" } } });
    for (const message of test.sent) expect(checkOutbound(message)).toEqual([]);
  });

  it("gives way in the order the sessions were last used, not opened", async () => {
    const test = setUp();
    cleanUp = test.stop;
    const first = test.freshTurn(1);
    const second = test.freshTurn(2);
    await test.runToIdle(first);
    await test.runToIdle(second);
    // Thread 1 runs again after Thread 2: Thread 2's session is now the least recently used.
    await test.runToIdle(turnStartMessage({ thread_id: first.payload.thread_id, agent_session: { mode: "continue", key: first.payload.agent_session.key }, mcp: null }));

    const third = test.freshTurn(3);
    test.runner.handleTurnStart(third);
    expect(test.answerTo(third)?.type).toBe("turn.accepted");
    expect(test.ofType("agent_session.closed").map((message) => message.payload.session_key)).toEqual([second.payload.agent_session.key]);
    await eventually(() => test.registry.find(third.payload.agent_session.key) !== undefined);
    expect(test.registry.find(first.payload.agent_session.key)?.busy).toBe(false);
  });

  it("counts an adapter that gave way until it has ended, even when the turn it gave way to never opened (Sol r1 S1)", async () => {
    const test = setUp();
    cleanUp = test.stop;
    const first = test.freshTurn(1);
    const second = test.freshTurn(2);
    await test.runToIdle(first);
    await test.runToIdle(second);
    let mostProcesses = 0;
    const sampler = setInterval(() => { mostProcesses = Math.max(mostProcesses, test.registry.processCount); }, 1);
    // A talk whose earlier session this PC never ran: Thread 1's session gives way, then the turn fails unstarted.
    const talk = turnStartMessage({ thread_id: "0192f0d0-3333-7000-8000-00000000000e", agent_session: { mode: "resume", key: "0192f0d0-5555-7000-8000-0000000a000e", resumes: "0192f0d0-5555-7000-8000-0000000a0ee1" } });
    test.runner.handleTurnStart(talk);
    expect(test.answerTo(talk)?.type).toBe("turn.accepted");
    await eventually(() => test.finished(talk) !== undefined);
    // Right after it, a fresh turn: it waits for an adapter to end, never starts a third.
    const third = test.freshTurn(3);
    test.runner.handleTurnStart(third);
    expect(test.answerTo(third)?.type).toBe("turn.accepted");
    await eventually(() => test.registry.find(third.payload.agent_session.key)?.busy === true);
    clearInterval(sampler);
    expect(mostProcesses).toBe(2);
    // Thread 1's session gave way to the talk; Thread 2's too only if Thread 1's adapter was still ending.
    const closed = test.ofType("agent_session.closed").map((message) => message.payload);
    expect(closed[0]).toEqual({ session_key: first.payload.agent_session.key, reason: "evicted" });
    expect(closed.every((payload) => payload.reason === "evicted")).toBe(true);
  });

  it("keeps every idle session where the server did not agree to eviction: the turn waits as before", async () => {
    const test = setUp({ evictionAgreed: false });
    cleanUp = test.stop;
    await test.runToIdle(test.freshTurn(1));
    await test.runToIdle(test.freshTurn(2));

    const third = test.freshTurn(3);
    test.runner.handleTurnStart(third);
    expect(test.answerTo(third)).toMatchObject({ type: "turn.rejected", payload: { retriable: true, problem: { code: "connector_busy" } } });
    expect(test.ofType("agent_session.closed")).toEqual([]);
    expect(test.registry.processCount).toBe(2);
  });

  it("gives every new Thread its own session where the PC owner set agents at once unlimited: none gives way", async () => {
    const test = setUp({ agentsAtOnce: '"unlimited"' });
    cleanUp = test.stop;
    for (const thread of [1, 2, 3]) await test.runToIdle(test.freshTurn(thread));
    expect(test.registry.processCount).toBe(3);
    expect(test.registry.free()).toBeNull();
    expect(test.ofType("agent_session.closed")).toEqual([]);
  });

  /** An API-key turn on a route that notes how many adapters still run when it starts, after `idle` Threads left theirs idle. */
  async function apiKeyTurnAfterIdleSessions(agentsAtOnce: string, idle: number, lowerTo: number | null) {
    const adaptersWhenItStarted: number[] = [];
    const holder: { registry: AcpSessionRegistry | null } = { registry: null };
    const apiKeyRoute: TurnRoute = {
      run: (execution) => {
        adaptersWhenItStarted.push(holder.registry?.processCount ?? -1);
        execution.result.conclude({ outcome: "completed", stopReason: "end_turn" });
        return Promise.resolve();
      },
    };
    const test = setUp({ agentsAtOnce, apiKeyRoute });
    holder.registry = test.registry;
    cleanUp = test.stop;
    for (let thread = 1; thread <= idle; thread += 1) await test.runToIdle(test.freshTurn(thread));
    if (lowerTo !== null) test.limits.agents_at_once = lowerTo;
    const apiKeyTurn = turnStartMessage({ route: { kind: "api_key", route_id: "local", model_id: "fake-model" } });
    test.runner.handleTurnStart(apiKeyTurn);
    expect(test.answerTo(apiKeyTurn)?.type).toBe("turn.accepted");
    await eventually(() => test.finished(apiKeyTurn) !== undefined);
    return { adaptersWhenItStarted, evicted: test.ofType("agent_session.closed").map((message) => message.payload.reason) };
  }

  it("starts an API-key turn only once the idle session that gave way to it has ended (Sol r1 S2)", async () => {
    expect(await apiKeyTurnAfterIdleSessions("1", 1, null)).toEqual({ adaptersWhenItStarted: [0], evicted: ["evicted"] });
  });

  it("fits a lowered limit again: as many idle sessions give way as it takes, before the turn starts (Sol r2 R2-1)", async () => {
    expect(await apiKeyTurnAfterIdleSessions("3", 3, 1)).toEqual({ adaptersWhenItStarted: [0], evicted: ["evicted", "evicted", "evicted"] });
  });

  it("fits a lowered limit before a Thread continues its open session: the idle ones used longest ago give way (Sol r3 R2-1)", async () => {
    const test = setUp({ agentsAtOnce: "3" });
    cleanUp = test.stop;
    const first = test.freshTurn(1);
    const second = test.freshTurn(2);
    const third = test.freshTurn(3);
    for (const start of [first, second, third]) await test.runToIdle(start);
    test.limits.agents_at_once = 1;
    const continued = turnStartMessage({ thread_id: third.payload.thread_id, agent_session: { mode: "continue", key: third.payload.agent_session.key }, mcp: null });
    test.runner.handleTurnStart(continued);
    expect(test.ofType("agent_session.closed").map((message) => message.payload)).toEqual([
      { session_key: first.payload.agent_session.key, reason: "evicted" },
      { session_key: second.payload.agent_session.key, reason: "evicted" },
    ]);
    expect(test.answerTo(continued)?.type).toBe("turn.accepted");
    await eventually(() => test.registry.processCount === 1);
  });

  it("counts a session already giving way as gone when it fits the limit again: no other session gives way for it (Sol r4 R4-1)", async () => {
    const test = setUp({ agentsAtOnce: "3" });
    cleanUp = test.stop;
    const sessions = [test.freshTurn(1), test.freshTurn(2), test.freshTurn(3)];
    for (const start of sessions) await test.runToIdle(start);
    test.limits.agents_at_once = 2;
    const continueThread = (start: AgentTurnStartMessage) =>
      turnStartMessage({ thread_id: start.payload.thread_id, agent_session: { mode: "continue", key: start.payload.agent_session.key }, mcp: null });
    // Back to back: the first session is still closing when the second continue arrives.
    const third = continueThread(required(sessions[2], "third"));
    const second = continueThread(required(sessions[1], "second"));
    test.runner.handleTurnStart(third);
    test.runner.handleTurnStart(second);
    expect([test.answerTo(third)?.type, test.answerTo(second)?.type]).toEqual(["turn.accepted", "turn.accepted"]);
    expect(test.ofType("agent_session.closed").map((message) => message.payload.session_key)).toEqual([required(sessions[0], "first").payload.agent_session.key]);
  });

  it("never gives up a busy session: with every slot busy the turn waits, and runs once one is idle", async () => {
    const test = setUp();
    cleanUp = test.stop;
    const first = test.freshTurn(1);
    const second = test.freshTurn(2);
    for (const start of [first, second]) {
      test.runner.handleTurnStart(start);
      await eventually(() => test.registry.find(start.payload.agent_session.key)?.busy === true);
    }

    const third = test.freshTurn(3);
    test.runner.handleTurnStart(third);
    expect(test.answerTo(third)).toMatchObject({ type: "turn.rejected", payload: { retriable: true, problem: { code: "connector_busy" } } });
    expect(test.ofType("agent_session.closed")).toEqual([]);
    expect(test.registry.processCount).toBe(2);

    // Thread 2's turn ends; the server offers Thread 3's turn again as its next attempt.
    test.runner.handleTurnCancel(test.cancel(second));
    await eventually(() => test.registry.find(second.payload.agent_session.key)?.busy === false);
    const again = { ...third, payload: { ...third.payload, attempt: 2 } };
    test.runner.handleTurnStart(again);
    expect(test.answerTo(again)?.type).toBe("turn.accepted");
    await eventually(() => test.registry.find(third.payload.agent_session.key)?.busy === true);
    expect(test.registry.processCount).toBe(2);
    expect(test.ofType("agent_session.closed").map((message) => message.payload)).toEqual([
      { session_key: second.payload.agent_session.key, reason: "evicted" },
    ]);
    // Thread 1's turn kept running throughout.
    expect(test.registry.find(first.payload.agent_session.key)?.busy).toBe(true);
    expect(test.finished(first)).toBeUndefined();
  });
});
