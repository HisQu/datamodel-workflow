import { afterEach, describe, expect, it } from "vitest";

import type { AgentAccounts } from "../../src/agentAccounts/agentAccounts.js";
import type { LogFields } from "../../src/logging/logger.js";
import type { PreferredReasoningEfforts } from "../../src/protocol/generated/serverToConnector.js";
import { currentModelIdOf } from "../../src/routes/acp/acpSessionOpener.js";
import { eventually, isProcessAlive, required } from "../support/fixtures.js";
import { closeAcpRoutes, setUp } from "./acpRouteHarness.js";

afterEach(closeAcpRoutes);

describe("the ACP route against a scripted fake agent", () => {
  it("runs a turn: no client file system or terminal, DMW's MCP over HTTP, mapped updates and usage", async () => {
    const test = setUp("complete");
    await test.run();
    const finished = test.result.build();
    const record = test.readRecord();

    expect(record.initialize?.clientCapabilities).toMatchObject({ fs: { readTextFile: false, writeTextFile: false }, terminal: false });
    // The Run's box is the working folder; the profile's own folder is opened beside it (T-3c).
    expect(record.newSession?.cwd).toBe(test.box);
    expect(record.newSession?.additionalDirectories).toEqual([test.workspace]);
    expect(record.newSession?.mcpServers).toEqual([
      { type: "http", name: "dmw", url: "https://dmw.example.invalid/mcp", headers: [{ name: "Authorization", value: "Bearer dmwm_fictional-token-for-tests-only" }] },
    ]);
    // The turn's input blocks, then the block naming the Run's box (T-3c).
    expect(record.prompt?.map((block) => block.type)).toEqual(["text", "text", "text"]);
    expect(JSON.stringify(record.prompt?.at(-1))).toContain("## Your folder");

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

  // Spec: the session hotfix of 14 Dec: after agent_session_unavailable the server closes the Thread's session on the PC
  // (agent_session.close) and asks one fresh replacement. The PC ends the old one in its own time (session/close, then
  // its process), so the replacement waits for that end instead of being refused for the Thread's and agent's folder.
  it("opens a fresh session of a Thread and agent once its earlier one, still closing, has ended", async () => {
    const earlierSession = { mode: "fresh" as const, key: "0192f0d0-5555-7000-8000-0000000c0df1" };
    const replacement = { mode: "fresh" as const, key: "0192f0d0-5555-7000-8000-0000000c0df2" };
    const test = setUp("slow_close", { agent_session: earlierSession });
    await test.run();
    const closing = test.registry.close(earlierSession.key);
    // Asked while the earlier one still closes: its adapter still runs, and no turn can find it.
    expect(test.registry.processCount).toBe(1);
    expect(test.registry.get(earlierSession.key)).toBeUndefined();
    const next = await test.runNext({ agent_session: replacement });
    await closing;
    expect(next.build()).toMatchObject({ outcome: "completed", provider_contact: "confirmed" });
    await test.registry.close(replacement.key);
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

  // Spec: TA-3 and security review M-8: a turn never runs in a mode other than the one its Run chose.
  it("fails before any prompt when the agent can't run in the permission mode the Run chose (security M-8)", async () => {
    // An agent run by a command: DMW can't tell its modes apart, so it runs only in its own, as "Auto".
    const test = setUp("permission_modes", { permission_mode: "full_access" });
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_unavailable" } });
    // The refusal names the Run's mode, so the web app tells it from an older connector's refusal of its owner's own.
    expect(test.result.build().problem?.details).toEqual({ reason: "permission_mode_unavailable", agent_id: "fake", permission_mode: "full_access" });
    expect(test.readRecord().prompt).toBeUndefined();
  });

  // Spec: D-4 of the connector-setup draft (15 Nov 09:41): what a Run is told of the agent that ran is checked
  // identity, never the agent's free text: a name that is no program name becomes the agent's ID on this PC, a
  // version that is no release version or a model ID that is not shaped as one becomes null, and the raw values
  // go to the PC's log.
  it("tells the Run only checked agent identity, its usage too, and keeps the agent's own text for the log", async () => {
    const test = setUp("unchecked_identity");
    await test.run();
    const finished = test.result.build();
    expect(finished).toMatchObject({ outcome: "completed", agent: { name: "fake", version: null, model_id: null } });
    expect(JSON.stringify(finished)).not.toMatch(/Bearer|dmwm_|fictional\/agent/);
    expect(test.logger.lines).toContainEqual({
      event: "acp_agent_identity_unchecked",
      fields: expect.objectContaining({ name: "Bearer dmwm_fictionaltoken0123456789", version: "see /home/fictional/agent.log", model_id: "Bearer dmwm_fictionaltoken0123456789" }) as LogFields,
    });
  });

  // Spec: F106 CN-5 selects a supplied thought_level before prompting; absence keeps the agent's own effort.
  it("prompts with the requested effort after selecting the model, keeping the default when absent", async () => {
    for (const effort of ["high", undefined, "medium"]) {
      const test = setUp("reasoning_efforts", { route: { kind: "agent", agent_id: "fake", model_id: "fake-model-b", ...(effort === undefined ? {} : { reasoning_effort: effort }) } });
      await test.run();
      expect(test.result.build()).toMatchObject({ outcome: "completed", agent: { model_id: "fake-model-b", reasoning_effort: effort ?? "medium" } });
      expect(test.readRecord().promptSelection).toEqual({ model: "fake-model-b", effort: effort ?? "medium" });
    }
  });

  // Spec: F106 "Standard" is a preference: the first of its levels the session offers runs, else the agent's own; the turn
  // records the level that ran and is never refused for it (live 25 Nov: a default "xhigh" the session lacked failed the Run).
  // An agent without thought_level runs Standard on its own terms, and records no level.
  const standardLevels: ["reasoning_efforts" | "complete", PreferredReasoningEfforts, string | undefined][] = [
    ["reasoning_efforts", ["xhigh", "high", "medium"], "high"],
    ["reasoning_efforts", ["xhigh"], "medium"],
    ["complete", ["high"], undefined],
  ];
  it.each(standardLevels)("runs Standard on an agent whose session offers %s: levels %j run on %s", async (scenario, preferred, ran) => {
    const test = setUp(scenario, { route: { kind: "agent", agent_id: "fake", model_id: null, preferred_reasoning_efforts: preferred } });
    await test.run();
    const result = test.result.build();
    expect(result).toMatchObject({ outcome: "completed" });
    expect(result.agent.reasoning_effort).toBe(ran);
    expect(Object.hasOwn(result.agent, "reasoning_effort")).toBe(ran !== undefined);
    expect(test.readRecord().promptSelection?.effort).toBe(ran);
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

  // Spec: Johannes, 2 Dec 17:22, "auto is standard": a turn from a server that names no mode runs as "Auto".
  it("runs an agent DMW can't tell the modes of in its own mode for Auto, the default (TA-3)", async () => {
    const session = { mode: "fresh" as const, key: "0192f0d0-5555-7000-8000-0000000c0de3" };
    const test = setUp("permission_modes", { agent_session: session });
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "completed" });
    expect(test.readRecord().setConfigOption).toBeUndefined();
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
    // The limit it ran past, so the Run names it and what to do (CN-11).
    expect(test.result.build()).toMatchObject({ outcome: "failed", problem: { code: "turn_timed_out", details: { timeout_seconds: 60 } } });
  });

  it("reports a missing login without contacting a provider, naming the agent so its PC offers the sign-in (F122)", async () => {
    const test = setUp("auth_required");
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_unavailable", details: { reason: "not_logged_in", agent_id: "fake" } } });
    expect(test.accounts.state("fake")).toEqual({ kind: "needs_sign_in" });
  });

  // Spec: connector.md TA-5b (orchestrator, 2 Dec, M5): a DMW-only turn uses DMW's own login, so its refusal, at the
  // session's open or at its prompt, fails the turn and moves only that login; the person's own stays as it was.
  it.each([["auth_required", "the session's open"], ["prompt_auth_required_late", "the prompt"]])(
    "keeps the person's own login signed in when a DMW-only turn is refused for a login at %s (%s)",
    async (scenario) => {
      const test = setUp(scenario, { agent_setup: "dmw_only" }, 'profile_environment_variable = "FAKE_AGENT_HOME"');
      test.accounts.beginCheck("fake").observe({ call: "session/prompt", outcome: "answered" });
      await test.run();
      expect(test.result.build().problem).toMatchObject({ code: "agent_unavailable", details: { reason: "not_logged_in" } });
      expect(test.accounts.state("fake").kind).toBe("signed_in");
      expect(test.accounts.state("fake", "dmw_only").kind).toBe("needs_sign_in");
    },
  );

  // Spec: package codex-session-open step 3, and D-4 (Johannes, 2 Dec 17:22: "Redacted and bounded (Recommended)"): a failed
  // session open tells the turn which stage failed, the ACP error's code and what to do in DMW's words, and the
  // agent's own words beside them, redacted; the PC's log keeps them whole.
  it("tells the turn a refused session's stage and ACP code, and the agent's words redacted", async () => {
    const test = setUp("session_new_refused");
    await test.run();
    const problem = test.result.build().problem;
    expect(test.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none" });
    expect(problem).toMatchObject({ code: "agent_failed", details: { stage: "session_new", agent_error_code: -32603 } });
    expect(problem?.detail).toContain("refused to open a session (ACP error -32603)");
    expect(problem?.detail).toContain("PC's page");
    expect(problem?.detail).not.toContain("invalid configuration");
    expect(problem?.details["agent_message"]).toContain("invalid configuration");
    const shown = JSON.stringify(problem);
    expect(shown).not.toContain("dmwm_fictional");
    expect(shown).not.toContain("someone");
    expect(test.logger.lines).toContainEqual({
      event: "acp_session_open_failed",
      fields: expect.objectContaining({ stage: "session_new", agent_error_code: -32603, agent_message: expect.stringContaining("invalid configuration") as string }) as LogFields,
    });
  });

  it("names an adapter that exits before it answers as the initialize stage", async () => {
    const test = setUp("exit_before_initialize");
    await test.run();
    expect(test.result.build().problem).toMatchObject({ code: "agent_failed", details: { stage: "initialize", reason: "exited" } });
    expect(test.result.build().problem?.detail).toContain("exited when it was started");
    expect(test.logger.lines).toContainEqual({ event: "acp_session_open_failed", fields: expect.objectContaining({ stage: "initialize", reason: "exited" }) as LogFields });
  });

  // Spec: CN-5 step 4, CN-12 and IM-RULES P-B: selecting the LLM is bounded like opening the session, and names its stage.
  // A continued session is the server's too: it is ended and the server is told it was lost.
  it("ends a turn whose agent never answers the LLM's selection at the limit, names the stage, and stops the adapter's tree", async () => {
    const session = { mode: "fresh" as const, key: "0192f0d0-5555-7000-8000-0000000c0de7" };
    const test = setUp("set_config_hangs", { agent_session: session }, "", "agent_session_open_timeout_seconds = 1");
    await test.run();
    const continued = await test.runNext({ agent_session: { mode: "continue", key: session.key }, route: { kind: "agent", agent_id: "fake", model_id: "fake-model-b" } });
    expect(continued.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_failed", details: { stage: "session_config", reason: "timed_out" } } });
    expect(continued.build().problem?.detail).toContain("did not answer in time while it set the session's LLM and mode");
    await eventually(() => !isProcessAlive(required(test.readRecord().grandchildPid)));
    expect(test.lostSessions).toEqual([`${session.key}:agent_exited`]);
  });

  // Spec: CN-11: the person's Stop reaches a turn whose agent has not answered the LLM's selection; nothing reached a provider.
  it("stops a turn at once while the agent has not answered the LLM's selection, and stops the adapter's tree", async () => {
    const test = setUp("set_config_hangs", { route: { kind: "agent", agent_id: "fake", model_id: "fake-model-b" } });
    const running = test.run();
    await eventually(() => test.readRecord().grandchildPid !== undefined);
    test.stop.abort("cancel");
    await running;
    expect(test.result.build()).toMatchObject({ outcome: "cancelled", provider_contact: "none" });
    await eventually(() => !isProcessAlive(required(test.readRecord().grandchildPid)));
    // Spec: CN-11: the person's Stop reaches a turn whose session is still opening; nothing reached a provider.
    // stops a turn at once while the agent has not answered session/new, and stops the adapter's tree.
    {
      const test = setUp("session_new_hangs");
      const running = test.run();
      await eventually(() => test.readRecord().grandchildPid !== undefined);
      test.stop.abort("cancel");
      await running;
      expect(test.result.build()).toMatchObject({ outcome: "cancelled", provider_contact: "none" });
      await eventually(() => !isProcessAlive(required(test.readRecord().grandchildPid)));
    }
  });

  // Spec: CN-12 and IM-RULES P-B: a session/new never answered ends the turn at the limit, names stage and why, stops the tree.
  it("ends a turn whose agent never answers session/new at the limit, names the stage, and stops the adapter's tree", async () => {
    const test = setUp("session_new_hangs", {}, "", "agent_session_open_timeout_seconds = 1");
    await test.run();
    expect(test.result.build()).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "agent_failed", details: { stage: "session_new", reason: "timed_out" } } });
    expect(test.result.build().problem?.detail).toContain("did not answer in time while it opened a session");
    await eventually(() => !isProcessAlive(required(test.readRecord().grandchildPid)));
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
    expect(problem).toMatchObject({ code: "agent_unavailable", details: { reason: "not_logged_in", agent_id: "fake", agent_error_code: -32000 } });
    expect(problem?.detail).toContain("not logged in");
    expect(test.accounts.state("fake")).toEqual({ kind: "needs_sign_in" });
  });

  // Spec: connector.md, agent account state (orchestrator, 30 Nov; Sol round 5): a turn's login check begins before its
  // prompt is sent, so a login request arriving after a sign-out failed meanwhile says nothing of that failure.
  it("leaves a sign-out that failed while the prompt ran to its own state, whatever the late answer says", async () => {
    const test = setUp("prompt_auth_required_late");
    const running = test.run();
    await eventually(() => test.contact.beforeCalls > 0, 15_000);
    await signOutFailed(test.accounts);
    await running;
    expect(test.result.build().problem).toMatchObject({ code: "agent_unavailable", details: { reason: "not_logged_in" } });
    expect(test.accounts.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_failed" });
    // Spec: connector.md TA-5b (orchestrator, 30 Nov 17:47): a turn whose `initialize` is refused for a login proves
    // nothing of the account, as for the probe; the turn still says the agent is not logged in.
    // leaves a kept failed sign-out as it is when a turn's initialize is refused for a login.
    {
      const test = setUp("initialize_auth_required");
      await signOutFailed(test.accounts);
      await test.run();
      expect(test.result.build().problem).toMatchObject({ code: "agent_unavailable", details: { reason: "not_logged_in" } });
      expect(test.accounts.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_failed" });
    }
  });

  // Spec: connector.md TA-5b (Sol round 6): a reason read from the error's words is the turn's diagnostic, never
  // evidence of the account: a "401" in a prompt's failure leaves a failed sign-out as it is.
  it("names a 401 in the agent's words as a missing login for the turn, and leaves the account state to ACP's own code", async () => {
    const test = setUp("prompt_401_text");
    await signOutFailed(test.accounts);
    await test.run();
    expect(test.result.build().problem).toMatchObject({ code: "agent_unavailable", details: { reason: "not_logged_in" } });
    expect(test.accounts.state("fake")).toEqual({ kind: "operation_failed", cause: "sign_out_failed" });
  });

  // Spec: F-2, and D-4 (Johannes, 2 Dec 17:22): the provider's refusal is named in DMW's words, the agent's beside them redacted.
  it("names the provider's refusal in DMW's words and sends the agent's redacted (F-2)", async () => {
    const test = setUp("prompt_usage_limit");
    await test.run();
    const problem = test.result.build().problem;
    // The agent is named, so the Run can offer a sign-in with another account on the PC's page (IM-THREAD, 30 Nov).
    expect(problem).toMatchObject({ code: "agent_failed", details: { reason: "usage_limit", limit: "usage", resets_at: null, agent_id: "fake", agent_error_code: -32603 } });
    expect(problem?.detail).toContain("reached a usage or rate limit");
    const shown = JSON.stringify(problem);
    expect(shown).not.toContain("sk-fictional");
    expect(shown).not.toContain("someone");
    expect(test.logger.lines).toContainEqual({ event: "acp_prompt_failed", fields: expect.objectContaining({ reason: "usage_limit", agent_message: expect.any(String) as string }) as LogFields });
  });
});

/** A sign-out of the fake agent that failed, as the runtime's agent control runs one. */
async function signOutFailed(accounts: AgentAccounts): Promise<void> {
  const start = accounts.start("fake", { operation: "sign_out", run: () => Promise.resolve("sign_out_failed") });
  if (start.kind === "started") await start.ended;
}
