import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { TurnJournal } from "../../src/journal/turnJournal.js";
import { silentLogger } from "../../src/logging/logger.js";
import { buildConnectorMessage } from "../../src/protocol/envelope.js";
import type { ConnectorToServerMessage, ServerMessageOfType, TurnFinished, UsageRecord } from "../../src/protocol/messages.js";
import { createProblem } from "../../src/protocol/problems.js";
import { checkOutbound } from "../../src/protocol/validation.js";
import { totalUsage } from "../../src/routes/turnResultBuilder.js";
import { AcpSessionRegistry } from "../../src/routes/acp/acpSessionRegistry.js";
import { CombinedSessionDirectory, type AgentSlots, type LiveSessionSummary, type SessionDirectory } from "../../src/routes/sessionDirectory.js";
import type { TurnExecution, TurnRoute } from "../../src/routes/turnRoute.js";
import type { ApprovalLevel, ToolConsentGate } from "../../src/tools/consent/toolConsent.js";
import { NodeToolRuntime } from "../../src/tools/node/nodeToolRuntime.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import { interruptedTurnResult, TurnRunner } from "../../src/turns/turnRunner.js";
import { eventually, everySlotFree, required, temporaryDirectory, testConfiguration, testRunBoxes, testServerOrigin, turnStartMessage } from "../support/fixtures.js";
import { askingCheck, toolTurnStartMessage } from "../support/toolTurnFixtures.js";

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
  toolConsent: ToolConsentGate = { check: () => ({ decision: "run" }) },
  agentSlots: AgentSlots = everySlotFree,
) {
  const sent: ConnectorToServerMessage[] = [];
  const route = new ScriptedRoute();
  const journal = TurnJournal.open(journalFile);
  const runner = new TurnRunner({
    serverOrigin: testServerOrigin,
    toolConsent,
    configuration: testConfiguration(extraToml),
    journal,
    routes: { agent: route, apiKey: route },
    sessions,
    agentIsReady: () => true,
    agentSlots,
    reportsModelDownload: () => true,
    outbound: { send: (message) => sent.push(message) },
    runBoxes: testRunBoxes(temporaryDirectory("runner-boxes")),
    logger: silentLogger,
    tools: new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("runner-data"), runtimes: [new NodeToolRuntime()], stderrLogBytes: 0, logger: silentLogger }),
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
    // Once its box is open and its route runs (T-3c).
    await eventually(() => test.route.runs.length === 1);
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

  // Spec: D-4 of the connector-setup draft (15 Nov 09:41): a Run is told only DMW's words. A result an earlier run
  // of the connector journaled (perhaps an older version, with the agent's or another program's text in it) is
  // resent with its code's DMW title, its reason code and checked identity; one journaled in this run as it is.
  it("resends an earlier run's journaled failure only through DMW's checked words, and this run's unchanged", async () => {
    const first = setUp();
    const start = turnStartMessage();
    first.runner.handleTurnStart(start);
    await eventually(() => first.route.runs.length === 1);
    first.route.finishAll();
    await eventually(() => first.ofType("turn.finished").length === 1);
    first.runner.resendPendingResults();
    expect(first.ofType("turn.finished")[1]?.payload).toEqual(first.ofType("turn.finished")[0]?.payload);

    // What a 0.1.10 connector journaled for a failed prompt.
    const raw = "Internal error: Bearer dmwm_fictionaltoken0123456789 at /home/fictional/.codex/config.toml";
    const journal = JSON.parse(fs.readFileSync(first.journalFile, "utf8")) as { turns: { result: TurnFinished }[] };
    const [record] = journal.turns;
    if (record === undefined) throw new Error("The journal holds no turn.");
    const failed = createProblem("agent_failed", `The agent failed. The agent said: "${raw}"`, start.message_id, { reason: "agent_error", agent_error_code: -32603, agent_message: raw });
    const agent = { name: "Bearer dmwm_fictionaltoken0123456789", version: "see /home/fictional/agent.log", model_id: "fake model a" };
    const usage: UsageRecord = { route_kind: "agent", agent_name: agent.name, agent_version: agent.version, provider: null, model_id: agent.model_id, input_tokens: 1, output_tokens: 1, cached_input_tokens: null, reasoning_tokens: null, cost: null, source: "agent_reported" };
    record.result = { ...record.result, outcome: "failed", stop_reason: null, problem: failed, agent, usage: { records: [usage], total: totalUsage([usage]) } };
    fs.writeFileSync(first.journalFile, JSON.stringify(journal));

    const restarted = setUp(first.journalFile);
    restarted.runner.resendPendingResults();
    const [resent] = restarted.ofType("turn.finished");
    expect(resent?.payload).toMatchObject({
      outcome: "failed",
      agent: { name: "unknown", version: null, model_id: null },
      problem: { code: "agent_failed", detail: failed.title, details: { reason: "agent_error" } },
    });
    expect(JSON.stringify(resent)).not.toMatch(/Bearer|dmwm_|home\/fictional|fake model/);
    expect(resent?.payload).toMatchObject({ agent_messages: ["A fictional answer."] }); // the transcript goes as journaled
    for (const message of restarted.sent) expect(checkOutbound(message)).toEqual([]);
  });

  // Spec: D-4, as above: a turn an older connector left unfinished gets its interrupted result on recovery from
  // what that connector journaled, so that result is resent through the same checked words.
  it("resends the interrupted result of a turn an earlier run left unfinished through DMW's checked words", () => {
    const journalFile = path.join(temporaryDirectory("runner"), "journal.json");
    const start = toolTurnStartMessage();
    TurnJournal.open(journalFile).recordAccepted({
      turnKind: "tool", turnId: start.payload.turn_id, attempt: 1, threadId: start.payload.thread_id, routeName: "python", startMessageId: start.message_id,
      runDigest: start.payload.run.run_digest,
      // What a 0.1.10 connector journaled before the tool's environment existed: uv's whole banner.
      runtime: { runtime: "python", runtime_version: "uv 0.9.17 (b0b2e1a 2025-12-01)", sdk_version: "0.0.1" },
    });
    const restarted = setUp(journalFile);
    restarted.journal.recoverInterruptedTurns((record) => interruptedTurnResult(record));
    restarted.runner.resendPendingResults();
    const [resent] = restarted.ofType("turn.finished");
    expect(resent?.payload).toMatchObject({ problem: { code: "turn_interrupted", details: {} }, run_report: { runtime: { runtime_version: "uv 0.9.17" } } });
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

  it("holds an agent slot for a new session and a running API-key turn: over agents_at_once a turn is busy and retriable, and the slot is free again once the turn ends (CN-14)", async () => {
    const slots = new AcpSessionRegistry(() => undefined, testConfiguration("agents_at_once = 1").limits, () => true);
    const test = setUp(undefined, "", noSessions, undefined, slots);
    const apiKeyTurn = turnStartMessage({ route: { kind: "api_key", route_id: "local", model_id: "fake-model" } });
    test.runner.handleTurnStart(apiKeyTurn);
    const agentTurn = turnStartMessage();
    test.runner.handleTurnStart(agentTurn);
    expect(test.ofType("turn.rejected").map((message) => message.payload)).toMatchObject([{ turn_id: agentTurn.payload.turn_id, retriable: true, problem: { code: "connector_busy" } }]);
    expect(slots.free()).toBe(0);
    await eventually(() => test.route.runs.length === 1);
    test.route.finishAll();
    await eventually(() => test.ofType("turn.finished").length === 1);
    expect(slots.free()).toBe(1);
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

  it("gives tool runs no agent slot: with every agent slot held, an agent's run_tool run and any other tool run still run (CN-14, W2-6)", async () => {
    const slots = new AcpSessionRegistry(() => undefined, testConfiguration("agents_at_once = 1").limits, () => true);
    const test = setUp(undefined, "", noSessions, undefined, slots);
    const parent = turnStartMessage();
    test.runner.handleTurnStart(parent);
    await eventually(() => test.route.runs.length === 1);
    expect(slots.free()).toBe(0);
    const tagged = toolTurnStartMessage();
    const runs = [toolTurnStartMessage(), { ...tagged, payload: { ...tagged.payload, called_in: parent.payload.turn_id } }];
    for (const run of runs) test.runner.handleTurnStart(run);
    await eventually(() => runs.every((run) => test.ofType("turn.finished").some((message) => message.payload.turn_id === run.payload.turn_id)), 15_000);
    expect(test.ofType("turn.rejected")).toEqual([]);
    test.route.finishAll();
    for (const message of test.sent) expect(checkOutbound(message)).toEqual([]);
  });

  it("asks before a run_tool run unless its agent's session is in the agent's mode that never asks (TA-3)", async () => {
    const levels: ApprovalLevel[] = [];
    const consent: ToolConsentGate = { check: (turn, level) => { levels.push(level); return askingCheck(turn); } };
    const parentSessions = new Map<string, LiveSessionSummary>();
    const sessions: SessionDirectory = { ...noSessions, find: (key) => parentSessions.get(key) };
    const test = setUp(undefined, "", sessions, consent);
    const neverAsks = [true, false];
    // Each parent in a Thread of its own: a Thread has one open turn at most (threads.md, invariant 4).
    const parents = neverAsks.map((_, index) => turnStartMessage({ thread_id: `0192f0d0-3333-7000-8000-0000000b000${String(index)}` }));
    for (const parent of parents) test.runner.handleTurnStart(parent);
    await eventually(() => test.route.runs.length === parents.length);
    // Each session as it states its mode once its turn runs.
    parents.forEach((parent, index) => {
      const key = parent.payload.agent_session.key;
      parentSessions.set(key, { key, routeKind: "agent", routeId: "fake", profileName: "dmw_tools_only", neverAsks: neverAsks[index] === true, skillServers: [], busy: true });
    });

    for (const parent of parents) {
      const run = toolTurnStartMessage();
      test.runner.handleTurnStart({ ...run, payload: { ...run.payload, thread_id: parent.payload.thread_id, called_in: parent.payload.turn_id } });
    }
    test.runner.handleTurnStart(toolTurnStartMessage());
    // A session in its agent's mode that never asks skips the question; another mode, and a run no agent asked for, ask.
    expect(levels).toEqual(["never_asks", "asks", "asks"]);
    test.route.finishAll();
    await test.runner.stopAll();
  });
});
