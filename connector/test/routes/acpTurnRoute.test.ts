import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import type { AgentObservations } from "../../src/capabilities/agentObservations.js";
import { silentLogger } from "../../src/logging/logger.js";
import type { ProgressEvent, TurnStart } from "../../src/protocol/messages.js";
import { currentModelIdOf } from "../../src/routes/acp/acpSessionOpener.js";
import { AcpSessionRegistry } from "../../src/routes/acp/acpSessionRegistry.js";
import { AcpTurnRoute } from "../../src/routes/acp/acpTurnRoute.js";
import { beginScopeChange } from "../../src/routes/acp/agentAccount/accountScopes.js";
import { resolveAgentTarget } from "../../src/routes/acp/agentTarget.js";
import type { JournaledAgentSession } from "../../src/journal/turnJournal.js";
import { TurnResultBuilder } from "../../src/routes/turnResultBuilder.js";
import { eventually, isProcessAlive, required, temporaryDirectory, testConfiguration, turnStartMessage, useFakeAgent } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

interface FakeAgentRecord {
  initialize?: { clientCapabilities: { fs: { readTextFile: boolean; writeTextFile: boolean }; terminal: boolean } };
  newSession?: { cwd: string; mcpServers: { name: string; type?: string; headers?: { name: string; value: string }[]; env?: { name: string; value: string }[] }[] };
  resumeSession?: { sessionId: string; cwd: string; mcpServers: { name: string }[] };
  loadSession?: { sessionId: string; cwd: string; mcpServers: { name: string }[] };
  setConfigOption?: { configId: string; value: string };
  prompt?: { type: string; text: string }[];
  promptSelection?: { model: string; effort: string };
  permissionAnswers?: Record<string, { outcome: { outcome: string; optionId?: string } }>;
  cancelled?: boolean;
  grandchildPid?: number;
  environmentNames?: string[];
  sentIdleModel?: string;
}

function setUp(scenario: string, routeOverrides: Partial<TurnStart> = {}, agentToml = "") {
  const directory = temporaryDirectory("acp");
  const workspace = path.join(directory, "workspace");
  fs.mkdirSync(workspace);
  const recordFile = path.join(directory, "record.json");
  useFakeAgent(scenario, recordFile);
  const configuration = testConfiguration(`
[workspaces.notes]
path = "${workspace.replaceAll("\\", "/")}"

[permission_profiles.notes-read]
workspace = "notes"
read = "allow"
write = "allow"
execute = "deny"
fetch = "deny"
`, agentToml);
  const lostSessions: string[] = [];
  // One turn at a time: no session gives way here.
  const registry = new AcpSessionRegistry((key, reason) => lostSessions.push(`${key}:${reason}`), configuration.limits, () => false);
  const observations: AgentObservations & { statuses: string[]; versions: (string | null)[]; contextWindows: string[]; sessionDefaultModels: (string | null)[] } = {
    statuses: [],
    versions: [],
    contextWindows: [],
    sessionDefaultModels: [],
    observeSession(_agentId, options) {
      this.sessionDefaultModels.push(currentModelIdOf(options));
    },
    observeStatus(_agentId, status) {
      this.statuses.push(status);
    },
    observeAgentVersion(_agentId, version) {
      this.versions.push(version);
    },
    observeContextWindow(agentId, modelId, observation) {
      this.contextWindows.push(`${agentId} ${modelId} ${String(observation.tokens)}${observation.authoritative ? " authoritative" : ""}`);
    },
  };
  /** The journal's part a `resume` turn reads: each session key's agent and own session ID (E-2). */
  const journaled = new Map<string, JournaledAgentSession>();
  const route = new AcpTurnRoute({
    configuration,
    dataDirectory: path.join(directory, "data"),
    connectorVersion: "0.0.0-test",
    mcpBridge: { command: process.execPath, args: ["bridge.js", "mcp-bridge"] },
    skillServerKeys: new InMemorySecretStore(),
    registry,
    agentSessions: { agentSessionOf: (key) => journaled.get(key) },
    agentObservations: observations,
    logger: silentLogger,
    recordsPersonalMemoryWrite: () => false,
  });
  const journal = (turn: TurnStart) => (agentSessionId: string) => {
    if (turn.route.kind === "agent") journaled.set(turn.agent_session.key, { agentId: turn.route.agent_id, agentSessionId });
  };
  const message = turnStartMessage({ permission_profile: "notes-read", ...routeOverrides });
  const result = new TurnResultBuilder(message.payload);
  const progress: ProgressEvent[] = [];
  const contact = { beforeCalls: 0, outputCalls: 0 };
  const stop = new AbortController();
  const run = () =>
    route.run({
      turn: message.payload,
      startMessageId: message.message_id,
      result,
      stopSignal: stop.signal,
      events: {
        progress: (event) => progress.push(event),
        beforeProviderContact: () => {
          contact.beforeCalls += 1;
          return Promise.resolve();
        },
        providerOutputArrived: () => {
          contact.outputCalls += 1;
          result.raiseProviderContact("confirmed");
        },
        agentSessionOpened: journal(message.payload),
      },
    });
  /** Another turn through the same route and sessions, such as one that continues a session. */
  const runNext = async (overrides: Partial<TurnStart>): Promise<TurnResultBuilder> => {
    const next = turnStartMessage({ permission_profile: "notes-read", ...overrides });
    const nextResult = new TurnResultBuilder(next.payload);
    await route.run({
      turn: next.payload,
      startMessageId: next.message_id,
      result: nextResult,
      stopSignal: new AbortController().signal,
      events: {
        progress: () => undefined,
        beforeProviderContact: () => Promise.resolve(),
        providerOutputArrived: () => { nextResult.raiseProviderContact("confirmed"); },
        agentSessionOpened: journal(next.payload),
      },
    });
    return nextResult;
  };
  const readRecord = (): FakeAgentRecord => (fs.existsSync(recordFile) ? (JSON.parse(fs.readFileSync(recordFile, "utf8")) as FakeAgentRecord) : {});
  const dataDirectory = path.join(directory, "data");
  /** The account scope the fake agent's turns run in: its user profile, as the turn resolves it. */
  const scopeKey = () => {
    const resolved = resolveAgentTarget("fake", required(configuration.agents["fake"]), "extend", dataDirectory);
    if (resolved.kind !== "resolved") throw new Error(resolved.reason);
    return resolved.target.scopeKey;
  };
  return { run, runNext, result, progress, contact, stop, readRecord, registry, lostSessions, observations, workspace, dataDirectory, scopeKey };
}

describe("the ACP route against a scripted fake agent", () => {
  it("runs a turn: no client file system or terminal, DMW's MCP over HTTP, mapped updates and usage", async () => {
    const test = setUp("complete");
    await test.run();
    const finished = test.result.build();
    const record = test.readRecord();

    expect(record.initialize?.clientCapabilities).toMatchObject({ fs: { readTextFile: false, writeTextFile: false }, terminal: false });
    expect(record.newSession?.cwd).toBe(test.workspace);
    expect(record.newSession?.mcpServers).toEqual([
      { type: "http", name: "dmw", url: "https://dmw.example.invalid/mcp", headers: [{ name: "Authorization", value: "Bearer dmwm_fictional-token-for-tests-only" }] },
    ]);
    expect(record.prompt?.map((block) => block.type)).toEqual(["text", "text"]);

    expect(finished).toMatchObject({ outcome: "completed", stop_reason: "end_turn", provider_contact: "confirmed", session_use: "isolated" });
    expect(finished.agent_messages).toEqual(["Reading the notes.", "Done."]);
    expect(finished.agent).toEqual({ name: "fake-agent", version: "0.0.1", model_id: "fake-model-a" });
    expect(finished.local_tool_calls.find((toolCall) => toolCall.tool_call_id === "t1")).toMatchObject({ tool_kind: "read", status: "completed", locations: ["notes.txt"] });
    expect(finished.local_tool_calls.find((toolCall) => toolCall.tool_call_id === "t2")?.locations).toEqual(["<outside workspace>"]);
    expect(finished.usage.records).toEqual([
      expect.objectContaining({ input_tokens: 1200, output_tokens: 300, cached_input_tokens: 100, reasoning_tokens: 40, cost: { amount: 0.25, currency: "USD" }, source: "agent_reported" }),
    ]);
    expect(test.contact.beforeCalls).toBe(1);
    // The largest window the turn stated, for the default model the session named (CAP-1 `observed`).
    expect(test.observations.contextWindows).toEqual(["fake fake-model-a 200000"]);
    expect(test.observations.versions).toEqual(["0.0.1"]);
    expect(test.progress.some((event) => event.kind === "plan")).toBe(true);
    expect(test.progress.filter((event) => event.kind === "message_delta").map((event) => event.message_index)).toEqual([0, 0, 1]);
    // Isolated sessions are closed after the turn; the server is not told it was lost.
    expect(test.registry.processCount).toBe(0);
    expect(test.lostSessions).toEqual([]);
  });

  it("starts the agent with an allow-list of the connector's environment: no key, token or SSH agent (security M-6)", async () => {
    const secrets = { DMW_TEST_FICTIONAL_API_KEY: "sk-fictional-0000", GITHUB_TOKEN: "ghp_fictional", SSH_AUTH_SOCK: "/tmp/fictional-agent.sock" };
    for (const [name, value] of Object.entries(secrets)) process.env[name] = value;
    try {
      const test = setUp("complete");
      await test.run();
      const names = (test.readRecord().environmentNames ?? []).map((name) => name.toUpperCase());
      expect(names).toContain("PATH");
      expect(names.filter((name) => Object.keys(secrets).includes(name))).toEqual([]);
    } finally {
      for (const name of Object.keys(secrets)) Reflect.deleteProperty(process.env, name);
    }
  });

  it("answers permission requests from the profile, with once options only", async () => {
    const test = setUp("complete");
    await test.run();
    const answers = test.readRecord().permissionAnswers;
    expect(answers?.["readInside"]?.outcome).toEqual({ outcome: "selected", optionId: "yes-once" });
    expect(answers?.["editOutside"]?.outcome).toEqual({ outcome: "selected", optionId: "no-once" });
    expect(answers?.["dmwTool"]?.outcome).toEqual({ outcome: "selected", optionId: "yes-once" });
    expect(answers?.["otherServer"]?.outcome).toEqual({ outcome: "selected", optionId: "no-once" });
  });

  it("gives an agent without HTTP MCP the stdio bridge with the token in its environment", async () => {
    const test = setUp("stdio_mcp");
    await test.run();
    const [server] = test.readRecord().newSession?.mcpServers ?? [];
    expect(server).toMatchObject({ name: "dmw", env: [{ name: "DMW_MCP_URL", value: "https://dmw.example.invalid/mcp" }, { name: "DMW_MCP_TOKEN", value: "dmwm_fictional-token-for-tests-only" }] });
  });

  it("observes a window only for an identified model: the last size the turn stated", async () => {
    const later = setUp("estimate_after_answer");
    await later.run();
    expect(later.observations.contextWindows).toEqual(["fake fake-model-a 120000"]);

    const unnamed = setUp("no_model_option");
    await unnamed.run();
    expect(unnamed.result.build()).toMatchObject({ outcome: "completed", agent: { model_id: null } });
    expect(unnamed.observations.contextWindows).toEqual([]);
  });

  it("files the window under the model the agent confirms, not the one the route asked for (R2-3)", async () => {
    const aliased = setUp("model_alias", { route: { kind: "agent", agent_id: "fake", model_id: "fake-model-b" } });
    await aliased.run();
    expect(aliased.result.build().agent.model_id).toBe("fake-model-b-2026-10");
    expect(aliased.observations.contextWindows).toEqual(["fake fake-model-b-2026-10 200000"]);
  });

  it("follows a model change within a turn and into the turn that continues the session (R2-3)", async () => {
    const session = { mode: "fresh" as const, key: "0192f0d0-5555-7000-8000-0000000c0de1" };
    const test = setUp("switch_mid_turn", { agent_session: session });
    await test.run();
    expect(test.result.build().agent.model_id).toBe("fake-model-b");
    // Its usage belongs to the model it ended on, too (R3-7).
    expect(test.result.build().usage.records.map((record) => record.model_id)).toEqual(["fake-model-b"]);
    // Sizes before the change were model A's: the window starts over with B's.
    expect(test.observations.contextWindows).toEqual(["fake fake-model-b 64000"]);

    // The next turn names no switch: the session's restated options say it is still on B.
    const continued = await test.runNext({ agent_session: { mode: "continue", key: session.key } });
    expect(continued.build()).toMatchObject({ outcome: "completed", agent: { model_id: "fake-model-b" } });
    expect(test.observations.contextWindows).toEqual(["fake fake-model-b 64000", "fake fake-model-b 200000"]);
    await test.registry.close(session.key);
  });

  it("keeps a session's config update between turns for the turn that continues it (R3-3)", async () => {
    const session = { mode: "fresh" as const, key: "0192f0d0-5555-7000-8000-0000000c0de2" };
    const test = setUp("idle_switch", { agent_session: session });
    await test.run();
    expect(test.result.build().agent.model_id).toBe("fake-model-a");
    // The agent states B while no turn runs: the session keeps it before the next turn starts.
    await eventually(() => test.readRecord().sentIdleModel === "fake-model-b");
    await eventually(() => currentModelIdOf(required(test.registry.get(session.key)).configOptions) === "fake-model-b");

    const continued = await test.runNext({ agent_session: { mode: "continue", key: session.key } });
    expect(continued.build()).toMatchObject({ outcome: "completed", agent: { model_id: "fake-model-b" } });
    expect(test.observations.contextWindows).toEqual(["fake fake-model-a 200000", "fake fake-model-b 200000"]);
    await test.registry.close(session.key);
  });

  // F105: a talk continues the isolated step's own session, which closed after its turn.
  const earlier = { mode: "isolated" as const, key: "0192f0d0-5555-7000-8000-0000000c0de3" };
  const talk = { mode: "resume" as const, key: "0192f0d0-5555-7000-8000-0000000c0de4", resumes: earlier.key };

  it("resumes the agent's own session with session/resume, in the same folder, and closes it after the turn", async () => {
    const test = setUp("resumable", { agent_session: earlier });
    await test.run();
    expect(test.registry.get(earlier.key)).toBeUndefined();
    const folder = required(test.readRecord().newSession).cwd;

    const resumed = await test.runNext({ agent_session: talk });
    const record = test.readRecord();
    expect(record.resumeSession).toMatchObject({ sessionId: "fake-session-1", cwd: folder });
    expect(record.resumeSession?.mcpServers.map((server) => server.name)).toEqual(["dmw"]);
    expect(resumed.build()).toMatchObject({ outcome: "completed", session_use: "resumed" });
    expect(test.registry.get(talk.key)).toBeUndefined();
  });

  it("loads the session where the agent offers only session/load, and its replay reaches no turn", async () => {
    const test = setUp("loadable", { agent_session: earlier });
    await test.run();

    const loaded = (await test.runNext({ agent_session: talk })).build();
    expect(test.readRecord().loadSession).toMatchObject({ sessionId: "fake-session-1" });
    expect(loaded).toMatchObject({ outcome: "completed", session_use: "resumed" });
    expect(loaded.agent_messages).not.toContain("replayed earlier answer");
  });

  it("refuses a resume before any provider contact when the agent offers neither or the PC never ran the session", async () => {
    const neither = setUp("complete", { agent_session: earlier });
    await neither.run();
    const refused = (await neither.runNext({ agent_session: talk })).build();
    expect(refused).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_session_unavailable" } });

    const unknown = setUp("resumable");
    const unknownResult = (await unknown.runNext({ agent_session: talk })).build();
    expect(unknownResult).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_session_unavailable" } });
    expect(unknown.readRecord().initialize).toBeUndefined();
  });

  it("selects the requested model, and fails before any prompt when it is not offered", async () => {
    const selected = setUp("complete", { route: { kind: "agent", agent_id: "fake", model_id: "fake-model-b" } });
    await selected.run();
    expect(selected.readRecord().setConfigOption).toMatchObject({ configId: "model", value: "fake-model-b" });
    expect(selected.result.build().agent.model_id).toBe("fake-model-b");
    expect(selected.observations.contextWindows).toEqual(["fake fake-model-b 200000"]);

    const missing = setUp("complete", { route: { kind: "agent", agent_id: "fake", model_id: "fake-model-z" } });
    await missing.run();
    expect(missing.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "model_unavailable" } });
    expect(missing.readRecord().prompt).toBeUndefined();
    expect(missing.contact.beforeCalls).toBe(0);
  });

  it("fails before any prompt when the agent does not offer the permission mode chosen for it (security M-8)", async () => {
    const test = setUp("permission_modes", {}, 'permission_mode = "read-only"');
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_unavailable" } });
    expect(test.readRecord().prompt).toBeUndefined();
  });

  // Spec: F106 CN-5 selects a supplied thought_level before prompting; absence keeps the agent's own effort.
  it("prompts with the requested effort after selecting the model, keeping the default when absent", async () => {
    for (const effort of ["high", undefined, "medium"]) {
      const test = setUp("reasoning_efforts", { route: { kind: "agent", agent_id: "fake", model_id: "fake-model-b", ...(effort === undefined ? {} : { reasoning_effort: effort }) } });
      await test.run();
      expect(test.result.build()).toMatchObject({ outcome: "completed", agent: { model_id: "fake-model-b" } });
      expect(test.readRecord().promptSelection).toEqual({ model: "fake-model-b", effort: effort ?? "medium" });
    }
  });

  // Spec: F106 reports the model a new session starts with; continuing a chosen model must not replace that default.
  it("observes the default before selection once per new session, not again when continuing", async () => {
    const session = { mode: "fresh" as const, key: "0192f0d0-5555-7000-8000-0000000c0de4" };
    const test = setUp("complete", { agent_session: session, route: { kind: "agent", agent_id: "fake", model_id: "fake-model-b" } });
    try {
      await test.run();
      const continued = await test.runNext({ agent_session: { mode: "continue", key: session.key } });
      expect(continued.build()).toMatchObject({ outcome: "completed", agent: { model_id: "fake-model-b" } });
      expect(test.observations.sessionDefaultModels).toEqual(["fake-model-a"]);
    } finally {
      await test.registry.close(session.key);
    }
  });

  // Spec: F106's unavailable-LLM decision stops an unoffered effort, including an agent without thought_level, before any prompt.
  it.each(["reasoning_efforts", "complete"])("fails an unoffered effort before prompting (%s)", async (scenario) => {
    const test = setUp(scenario, { route: { kind: "agent", agent_id: "fake", model_id: null, reasoning_effort: "unoffered-effort" } });
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "model_unavailable" } });
    expect(test.result.build().problem?.detail).toContain("unoffered-effort");
    expect(test.readRecord().prompt).toBeUndefined();
    expect(test.contact.beforeCalls).toBe(0);
  });

  it("runs the turn in the permission mode chosen for the agent (TA-3)", async () => {
    const session = { mode: "fresh" as const, key: "0192f0d0-5555-7000-8000-0000000c0de3" };
    const test = setUp("permission_modes", { agent_session: session }, 'permission_mode = "fake-full-access"');
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "completed" });
    expect(test.readRecord().setConfigOption).toMatchObject({ configId: "mode", value: "fake-full-access" });
    // An agent run by a command has no mode DMW knows never asks, whatever its mode is called: its run_tool runs ask.
    expect(test.registry.find(session.key)?.neverAsks).toBe(false);
    await test.registry.close(session.key);
  });

  it("cancels through session/cancel when the agent honours it", async () => {
    const test = setUp("honour_cancel");
    const running = test.run();
    await eventually(() => test.readRecord().prompt !== undefined);
    test.stop.abort("cancel");
    await running;
    expect(test.readRecord().cancelled).toBe(true);
    expect(test.result.build()).toMatchObject({ outcome: "cancelled", stop_reason: "cancelled", provider_contact: "possible" });
  });

  it("kills the whole process tree when the agent ignores the cancel, and reports the session lost", async () => {
    const test = setUp("hang");
    const running = test.run();
    await eventually(() => test.readRecord().grandchildPid !== undefined);
    const grandchildPid = required(test.readRecord().grandchildPid, "grandchild PID");
    expect(isProcessAlive(grandchildPid)).toBe(true);
    test.stop.abort("cancel");
    await running;
    expect(test.result.build()).toMatchObject({ outcome: "cancelled", provider_contact: "possible" });
    await eventually(() => !isProcessAlive(grandchildPid));
    expect(test.lostSessions).toHaveLength(1);
    expect(test.lostSessions[0]).toMatch(/:agent_exited$/);
  });

  it("finishes a turn past its time limit as failed with turn_timed_out", async () => {
    const test = setUp("hang");
    const running = test.run();
    await eventually(() => test.readRecord().grandchildPid !== undefined);
    test.stop.abort("timeout");
    await running;
    expect(test.result.build()).toMatchObject({ outcome: "failed", problem: { code: "turn_timed_out" } });
  });

  // Spec (plan C1-P1 "Connector: one scope-aware native account operation"; lead, 7 Nov, point 2):
  // a session opened before the agent's login changed, by this connector process or another one
  // sharing the login, never runs another turn: the next turn starts a fresh session instead.
  it("doesn't continue a session opened before the agent's login changed", async () => {
    const session = { mode: "fresh" as const, key: "0192f0d0-5555-7000-8000-0000000c0de7" };
    const test = setUp("complete", { agent_session: session });
    await test.run();
    expect(test.result.build().outcome).toBe("completed");
    // Another process signs the same login out, holding the scope while it does.
    const change = beginScopeChange(test.dataDirectory, test.scopeKey());
    if (change.kind !== "held") throw new Error("The scope should be free between turns.");
    change.change.changed();
    change.change.release();
    const continued = (await test.runNext({ agent_session: { mode: "continue", key: session.key } })).build();
    expect(continued).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_session_unavailable" } });
    expect(test.lostSessions).toEqual([`${session.key}:agent_exited`]);
    expect(test.registry.get(session.key)).toBeUndefined();
  });

  // Spec (plan C1-P1: "Logout uses the same serialization and blocks new turns for that target
  // while it runs"; lead, 7 Nov, point 3: through the turn's own explicit outcome, no retry).
  it("starts no turn while an account operation changes the agent's login", async () => {
    const test = setUp("complete");
    const change = beginScopeChange(test.dataDirectory, test.scopeKey());
    if (change.kind !== "held") throw new Error("The scope should be free.");
    try {
      await test.run();
      expect(test.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_unavailable" } });
      expect(test.readRecord().initialize).toBeUndefined();
    } finally {
      change.change.release();
    }
    // Once it has ended, turns run again.
    expect((await test.runNext({})).build().outcome).toBe("completed");
  });

  it("reports a missing login without contacting a provider", async () => {
    const test = setUp("auth_required");
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_unavailable" } });
    expect(test.observations.statuses).toEqual(["not_logged_in"]);
  });

  it("reports an adapter that dies during the prompt as agent_failed with possible contact", async () => {
    const test = setUp("crash");
    await test.run();
    expect(test.result.build()).toMatchObject({
      outcome: "failed",
      provider_contact: "possible",
      problem: { code: "agent_failed", detail: "The agent's program exited during the turn.", details: { reason: "exited" } },
    });
  });

  it("keeps a login request during the prompt as its reason and marks the agent not logged in (F-2)", async () => {
    const test = setUp("prompt_auth_required");
    await test.run();
    const problem = test.result.build().problem;
    expect(problem).toMatchObject({ code: "agent_unavailable", details: { reason: "not_logged_in", agent_error_code: -32000 } });
    expect(problem?.detail).toContain("not logged in");
    expect(test.observations.statuses).toEqual(["not_logged_in"]);
  });

  it("names the provider's refusal and passes the agent's words on without the key or the path (F-2)", async () => {
    const test = setUp("prompt_usage_limit");
    await test.run();
    const problem = test.result.build().problem;
    expect(problem).toMatchObject({ code: "agent_failed", details: { reason: "usage_limit", agent_error_code: -32603 } });
    const shown = JSON.stringify(problem);
    expect(shown).toContain("usage limit");
    expect(shown).not.toContain("sk-fictional");
    expect(shown).not.toContain("someone");
  });
});
