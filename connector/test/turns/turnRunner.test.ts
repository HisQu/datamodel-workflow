import path from "node:path";

import { describe, expect, it } from "vitest";

import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { TurnJournal } from "../../src/journal/turnJournal.js";
import { silentLogger } from "../../src/logging/logger.js";
import { buildConnectorMessage } from "../../src/protocol/envelope.js";
import type { ConnectorToServerMessage, ServerMessageOfType } from "../../src/protocol/messages.js";
import { checkOutbound } from "../../src/protocol/validation.js";
import { CombinedSessionDirectory, type LiveSessionSummary, type SessionDirectory } from "../../src/routes/sessionDirectory.js";
import type { TurnExecution, TurnRoute } from "../../src/routes/turnRoute.js";
import type { ApprovalLevel, ToolConsentGate } from "../../src/tools/consent/toolConsent.js";
import { NodeToolRuntime } from "../../src/tools/node/nodeToolRuntime.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import { interruptedTurnResult, TurnRunner } from "../../src/turns/turnRunner.js";
import { eventually, required, temporaryDirectory, testConfiguration, testServerOrigin, turnStartMessage } from "../support/fixtures.js";
import { toolTurnStartMessage } from "../support/toolTurnFixtures.js";

/** A route that records its runs and finishes when told to. */
class ScriptedRoute implements TurnRoute {
  readonly runs: TurnExecution[] = [];
  private releases: (() => void)[] = [];

  run(execution: TurnExecution): Promise<void> {
    this.runs.push(execution);
    return new Promise((resolve) => {
      this.releases.push(() => {
        execution.result.conclude(
          execution.stopSignal.aborted ? { outcome: "cancelled" } : { outcome: "completed", stopReason: "end_turn" },
        );
        resolve();
      });
      execution.stopSignal.addEventListener("abort", () => { this.finishAll(); });
      void execution.events.beforeProviderContact().then(() => {
        execution.result.raiseProviderContact("possible");
        execution.result.appendMessageText("m", "A fictional answer.");
      });
    });
  }

  finishAll(): void {
    for (const release of this.releases.splice(0)) release();
  }
}

const noSessions: SessionDirectory = new CombinedSessionDirectory([]);

function setUp(
  journalFile = path.join(temporaryDirectory("runner"), "journal.json"),
  extraToml = "",
  sessions = noSessions,
  toolConsent: ToolConsentGate = { check: () => "run" },
  configuration = testConfiguration(extraToml),
) {
  const sent: ConnectorToServerMessage[] = [];
  const route = new ScriptedRoute();
  const journal = TurnJournal.open(journalFile);
  const runner = new TurnRunner({
    serverOrigin: testServerOrigin,
    toolConsent,
    configuration,
    journal,
    routes: { agent: route, apiKey: route },
    sessions,
    agentIsReady: () => true,
    agentProcessCount: () => 0,
    outbound: { send: (message) => sent.push(message) },
    logger: silentLogger,
    tools: new ToolRunner({ dataDirectory: temporaryDirectory("runner-data"), runtimes: [new NodeToolRuntime()], stderrLogBytes: 0, logger: silentLogger }),
  });
  const ofType = <T extends ConnectorToServerMessage["type"]>(type: T) =>
    sent.filter((message): message is Extract<ConnectorToServerMessage, { type: T }> => message.type === type);
  return { runner, route, journal, sent, ofType, journalFile };
}

function finishedAck(turnId: string): ServerMessageOfType<"turn.finished.ack"> {
  return { ...turnStartMessage(), type: "turn.finished.ack", payload: { turn_id: turnId, entry_number: 45 } };
}

describe("the turn runner", () => {
  it("accepts, runs and reports a turn; every message it sends matches the schema", async () => {
    const test = setUp();
    const start = turnStartMessage();
    test.runner.handleTurnStart(start);
    expect(test.ofType("turn.accepted")[0]).toMatchObject({ in_reply_to: start.message_id, payload: { turn_id: start.payload.turn_id, attempt: 1 } });
    await eventually(() => test.route.runs.length === 1);
    test.route.finishAll();
    await eventually(() => test.ofType("turn.finished").length === 1);
    expect(test.ofType("turn.finished")[0]?.payload).toMatchObject({ outcome: "completed", provider_contact: "possible", agent_messages: ["A fictional answer."] });
    for (const message of test.sent) expect(checkOutbound(message)).toEqual([]);
  });

  it("answers a repeated turn.start with the turn's state and never starts it again", async () => {
    const test = setUp();
    const start = turnStartMessage();
    test.runner.handleTurnStart(start);
    test.runner.handleTurnStart({ ...start, message_id: turnStartMessage().message_id });
    expect(test.ofType("turn.status")[0]?.payload).toEqual({ turn_id: start.payload.turn_id, state: "running" });
    test.route.finishAll();
    await eventually(() => test.ofType("turn.finished").length === 1);
    test.runner.handleTurnFinishedAck(finishedAck(start.payload.turn_id));
    test.runner.handleTurnStart(start);
    expect(test.ofType("turn.status").at(-1)?.payload.state).toBe("delivered");
    expect(test.route.runs).toHaveLength(1);
  });

  it("after a restart reports an interrupted turn once and does not run it on a repeated turn.start", async () => {
    const first = setUp();
    const start = turnStartMessage();
    first.runner.handleTurnStart(start);
    await eventually(() => first.journal.stateOf(start.payload.turn_id) === "running");
    // The connector process dies here, with the prompt possibly sent.

    const restarted = setUp(first.journalFile);
    restarted.journal.recoverInterruptedTurns((record) => interruptedTurnResult(record));
    restarted.runner.resendPendingResults();
    expect(restarted.ofType("turn.finished")[0]?.payload).toMatchObject({ outcome: "failed", provider_contact: "possible", problem: { code: "turn_interrupted" } });
    restarted.runner.handleTurnStart(start);
    expect(restarted.ofType("turn.status")[0]?.payload.state).toBe("finishing");
    expect(restarted.route.runs).toHaveLength(0);
  });

  it("rejects a continue turn whose session is gone, not retriable, contacting nothing", () => {
    const test = setUp();
    const start = turnStartMessage({ agent_session: { mode: "continue", key: "0192f0d0-5555-7000-8000-00000000cccc" }, mcp: null });
    test.runner.handleTurnStart(start);
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: false, problem: { code: "agent_session_unavailable", request_id: start.message_id } });
    expect(test.journal.find(start.payload.turn_id)).toBeUndefined();
    expect(test.route.runs).toHaveLength(0);
  });

  it("rejects a turn whose MCP endpoint is not on the paired server's origin, before any agent starts (security M-5)", () => {
    for (const url of ["https://elsewhere.example.invalid/mcp", "http://dmw.example.invalid/mcp", "https://user:secret@dmw.example.invalid/mcp", "not a url"]) {
      const test = setUp();
      const start = turnStartMessage({ mcp: { url, token: "dmwm_fictional-token-for-tests-only", expires_at: "2026-10-20T00:00:00.000Z" } });
      test.runner.handleTurnStart(start);
      expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: false, problem: { code: "protocol_message_invalid" } });
      expect(test.route.runs).toHaveLength(0);
    }
  });

  it("rejects input that does not match its digest", () => {
    const test = setUp();
    const start = turnStartMessage();
    test.runner.handleTurnStart({ ...start, payload: { ...start.payload, input_digest: `sha256:${"0".repeat(64)}` } });
    expect(test.ofType("turn.rejected")[0]?.payload.problem.code).toBe("turn_input_digest_mismatch");
  });

  it("rejects a turn over the concurrency limit as busy and retriable", () => {
    const test = setUp(undefined, "maximum_concurrent_turns = 1");
    test.runner.handleTurnStart(turnStartMessage());
    const second = turnStartMessage();
    test.runner.handleTurnStart(second);
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ turn_id: second.payload.turn_id, retriable: true, problem: { code: "connector_busy" } });
    expect(test.runner.freeTurnSlots()).toBe(0);
    test.route.finishAll();
  });

  it("drains before an update: a new turn is busy and retriable, the running one finishes, none is cancelled", async () => {
    const test = setUp();
    test.runner.handleTurnStart(turnStartMessage());
    await eventually(() => test.route.runs.length === 1);
    let drained = false;
    const draining = test.runner.drain().then(() => { drained = true; });
    const later = turnStartMessage();
    test.runner.handleTurnStart(later);
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ turn_id: later.payload.turn_id, retriable: true, problem: { code: "connector_busy" } });
    expect(drained).toBe(false);
    test.route.finishAll();
    await draining;
    expect(test.ofType("turn.finished").map((message) => message.payload.outcome)).toEqual(["completed"]);
  });

  it("acknowledges a cancel and finishes the turn cancelled", async () => {
    const test = setUp();
    const start = turnStartMessage();
    test.runner.handleTurnStart(start);
    await eventually(() => test.route.runs.length === 1);
    test.runner.handleTurnCancel({ ...start, type: "turn.cancel", payload: { turn_id: start.payload.turn_id, reason: "participant" } });
    expect(test.ofType("turn.cancel.ack")[0]?.payload).toEqual({ turn_id: start.payload.turn_id, state: "cancelling" });
    await eventually(() => test.ofType("turn.finished").length === 1);
    expect(test.ofType("turn.finished")[0]?.payload.outcome).toBe("cancelled");
    test.runner.handleTurnCancel({ ...start, type: "turn.cancel", payload: { turn_id: start.payload.turn_id, reason: "participant" } });
    expect(test.ofType("turn.cancel.ack")[1]?.payload.state).toBe("already_finished");
  });

  it("coalesces progress and sends it numbered", async () => {
    const test = setUp();
    test.runner.handleTurnStart(turnStartMessage());
    await eventually(() => test.route.runs.length === 1);
    const events = required(test.route.runs[0], "route run").events;
    events.progress({ kind: "message_delta", message_index: 0, text: "Hel" });
    events.progress({ kind: "message_delta", message_index: 0, text: "lo" });
    await eventually(() => test.ofType("turn.progress").length === 1);
    expect(test.ofType("turn.progress")[0]?.payload).toMatchObject({ progress_sequence: 1, events: [{ kind: "message_delta", message_index: 0, text: "Hello" }] });
    test.route.finishAll();
    expect(checkOutbound(buildConnectorMessage("turn.progress", required(test.ofType("turn.progress")[0], "progress").payload))).toEqual([]);
  });

  it("runs each agent's run_tool run in its agent turn's slot: two parents holding both slots both get their runs (W2-6)", async () => {
    const test = setUp();
    const parents = [turnStartMessage(), turnStartMessage()];
    for (const parent of parents) test.runner.handleTurnStart(parent);
    await eventually(() => test.route.runs.length === 2);
    expect(test.runner.freeTurnSlots()).toBe(0);

    const untagged = toolTurnStartMessage();
    test.runner.handleTurnStart(untagged);
    const runs = parents.map((parent) => {
      const run = toolTurnStartMessage();
      return { ...run, payload: { ...run.payload, called_in: parent.payload.turn_id } };
    });
    for (const run of runs) test.runner.handleTurnStart(run);

    expect(test.ofType("turn.rejected").map((message) => message.payload)).toMatchObject([
      { turn_id: untagged.payload.turn_id, retriable: true, problem: { code: "connector_busy" } },
    ]);
    await eventually(() => runs.every((run) => test.ofType("turn.finished").some((message) => message.payload.turn_id === run.payload.turn_id)), 15_000);
    const outcomes = runs.map((run) => test.ofType("turn.finished").find((message) => message.payload.turn_id === run.payload.turn_id)?.payload.outcome);
    expect(outcomes).toEqual(["completed", "completed"]);
    expect(test.runner.freeTurnSlots()).toBe(0);
    test.route.finishAll();
    for (const message of test.sent) expect(checkOutbound(message)).toEqual([]);
  });

  it("counts a run_tool run as its own turn once its agent turn ends, so no limit is bypassed (W2-6)", async () => {
    const test = setUp();
    const parents = [turnStartMessage(), turnStartMessage()];
    for (const parent of parents) test.runner.handleTurnStart(parent);
    await eventually(() => test.route.runs.length === 2);
    for (const parent of parents) {
      const run = toolTurnStartMessage({ behaviour: "sleep" });
      test.runner.handleTurnStart({ ...run, payload: { ...run.payload, called_in: parent.payload.turn_id } });
    }
    await eventually(() => test.runner.runningTurns().length === 4);

    test.route.finishAll();
    await eventually(() => test.runner.runningTurns().length === 2);
    const later = turnStartMessage();
    test.runner.handleTurnStart(later);

    expect(test.runner.freeTurnSlots()).toBe(0);
    expect(test.ofType("turn.rejected").map((message) => message.payload)).toMatchObject([
      { turn_id: later.payload.turn_id, retriable: true, problem: { code: "connector_busy" } },
    ]);
    await test.runner.stopAll();
  });

  it("asks before a run_tool run unless its agent's session is in the agent's mode that never asks (TA-3)", async () => {
    const levels: ApprovalLevel[] = [];
    const consent: ToolConsentGate = { check: (_turn, level) => { levels.push(level); return "ask"; } };
    const parentSessions = new Map<string, LiveSessionSummary>();
    const sessions: SessionDirectory = { ...noSessions, find: (key) => parentSessions.get(key) };
    // The built-in agents, on, as a PC without any connector.toml has them.
    const builtIns = parseConfiguration("[limits]\nmaximum_concurrent_turns = 5\nmaximum_concurrent_tool_runs = 5\n", "built-ins.toml");
    const test = setUp(undefined, "", sessions, consent, builtIns);
    const modes: readonly (readonly [string, string])[] = [["claude-code", "bypassPermissions"], ["claude-code", "default"], ["codex", "agent-full-access"], ["opencode", "bypassPermissions"]];
    const parents = modes.map(([agentId]) => turnStartMessage({ route: { kind: "agent", agent_id: agentId, model_id: null } }));
    for (const parent of parents) test.runner.handleTurnStart(parent);
    await eventually(() => test.route.runs.length === parents.length);
    // Each session as the agent states it once its turn runs.
    parents.forEach((parent, index) => {
      const [agentId, permissionMode] = modes[index] ?? ["", ""];
      const key = parent.payload.agent_session.key;
      parentSessions.set(key, { key, routeKind: "agent", routeId: agentId, profileName: "dmw_tools_only", permissionMode, skillServers: [], busy: true });
    });

    for (const parent of parents) {
      const run = toolTurnStartMessage();
      test.runner.handleTurnStart({ ...run, payload: { ...run.payload, called_in: parent.payload.turn_id } });
    }
    test.runner.handleTurnStart(toolTurnStartMessage());
    // Claude Code's and Codex's own never-asking modes skip the question; its manual mode, an agent DMW knows no such mode of, and a run no agent asked for ask.
    expect(levels).toEqual(["never_asks", "asks", "never_asks", "asks", "asks"]);
    test.route.finishAll();
    await test.runner.stopAll();
  });
});
