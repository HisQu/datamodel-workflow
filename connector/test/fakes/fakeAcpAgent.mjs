#!/usr/bin/env node
// A scripted ACP agent for tests, built with the ACP SDK's agent side. It never contacts
// a provider. The JSON file named by its first argument (test/support/fixtures.ts
// `useFakeAgent`) picks the `scenario` and names the `recordFile` that receives what the
// connector sent, so tests can check it. Not the environment: the connector passes agents
// an allow-list of it only (security review M-6).
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { Readable, Writable } from "node:stream";

import { agent, methods, ndJsonStream, PROTOCOL_VERSION, RequestError } from "@agentclientprotocol/sdk";

const settingsFile = process.argv[2];
const settings = settingsFile && fs.existsSync(settingsFile) ? JSON.parse(fs.readFileSync(settingsFile, "utf8")) : {};
const scenario = settings.scenario ?? "complete";
const recordFile = settings.recordFile;
const record = {};
const sessions = new Map();

function remember(key, value) {
  record[key] = value;
  if (recordFile) writeRecordAtomically(JSON.stringify(record));
}

/**
 * The test polls the record while this agent runs: written in place, it could read half a
 * file. A rename swaps whole files; Windows may refuse it for a moment while the test reads.
 */
function writeRecordAtomically(text) {
  const temporary = `${recordFile}.${String(process.pid)}.tmp`;
  fs.writeFileSync(temporary, text);
  for (let attempt = 1; ; attempt += 1) {
    try {
      fs.renameSync(temporary, recordFile);
      return;
    } catch (error) {
      if (attempt >= 20 || !["EPERM", "EBUSY", "EACCES"].includes(error.code)) throw error;
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 5);
    }
  }
}

const modelOption = {
  id: "model",
  name: "Model",
  category: "model",
  type: "select",
  currentValue: "fake-model-a",
  options: [
    { value: "fake-model-a", name: "Fake model A" },
    { value: "fake-model-b", name: "Fake model B" },
  ],
};

const effortOption = {
  id: "reasoning",
  name: "Reasoning effort",
  category: "thought_level",
  type: "select",
  currentValue: "medium",
  options: [{ group: "efforts", name: "Efforts", options: [{ value: "medium", name: "Medium" }, { value: "high", name: "High" }] }],
};

/** `permission_modes`: the agent's own permission modes, as Claude Code's and Codex's adapters offer theirs. */
const modeOption = {
  id: "mode",
  name: "Mode",
  category: "mode",
  type: "select",
  currentValue: "fake-manual",
  options: [
    { value: "fake-manual", name: "Fake manual", description: "Asks before acting" },
    { value: "fake-full-access", name: "Fake full access" },
  ],
};

const update = (client, sessionId, sessionUpdate) =>
  client.notify(methods.client.session.update, { sessionId, update: sessionUpdate });

const permissionOptions = [
  { optionId: "yes-always", name: "Always allow", kind: "allow_always" },
  { optionId: "yes-once", name: "Allow", kind: "allow_once" },
  { optionId: "no-once", name: "Reject", kind: "reject_once" },
  { optionId: "no-always", name: "Always reject", kind: "reject_always" },
];

async function completeTurn(client, sessionId, session) {
  await update(client, sessionId, { sessionUpdate: "agent_thought_chunk", content: { type: "text", text: "thinking" } });
  // An estimate first, as an adapter may send before the provider's answer states the window.
  await update(client, sessionId, { sessionUpdate: "usage_update", used: 300, size: 150000 });
  await update(client, sessionId, { sessionUpdate: "agent_message_chunk", messageId: "m1", content: { type: "text", text: "Reading " } });
  await update(client, sessionId, { sessionUpdate: "agent_message_chunk", messageId: "m1", content: { type: "text", text: "the notes." } });
  const inside = path.join(session.cwd, "notes.txt");
  const outside = path.resolve(session.cwd, "..", "outside.txt");
  await update(client, sessionId, { sessionUpdate: "tool_call", toolCallId: "t1", title: "Read notes", kind: "read", status: "pending", locations: [{ path: inside }] });
  const answers = {};
  answers.readInside = await client.request(methods.client.session.requestPermission, {
    sessionId,
    toolCall: { toolCallId: "t1", title: "Read notes", kind: "read", locations: [{ path: inside }] },
    options: permissionOptions,
  });
  answers.editOutside = await client.request(methods.client.session.requestPermission, {
    sessionId,
    toolCall: { toolCallId: "t2", title: "Edit outside", kind: "edit", locations: [{ path: outside }] },
    options: permissionOptions,
  });
  answers.dmwTool = await client.request(methods.client.session.requestPermission, {
    sessionId,
    toolCall: { toolCallId: "t3", title: "mcp__dmw__read_source_text", kind: "other", _meta: { claudeCode: { toolName: "mcp__dmw__read_source_text" } } },
    options: permissionOptions,
  });
  answers.otherServer = await client.request(methods.client.session.requestPermission, {
    sessionId,
    toolCall: { toolCallId: "t4", title: "MCP lookup on zotero", kind: "other" },
    options: permissionOptions,
  });
  remember("permissionAnswers", answers);
  await update(client, sessionId, { sessionUpdate: "tool_call_update", toolCallId: "t1", status: "completed" });
  await update(client, sessionId, { sessionUpdate: "plan", entries: [{ content: "Annotate", priority: "high", status: "in_progress" }] });
  await update(client, sessionId, { sessionUpdate: "agent_message_chunk", messageId: "m2", content: { type: "text", text: "Done." } });
  await update(client, sessionId, { sessionUpdate: "usage_update", used: 1200, size: 200000, cost: { amount: 0.25, currency: "USD" } });
  // An adapter's estimate again after the answer, smaller than the window it stated.
  if (scenario === "estimate_after_answer") await update(client, sessionId, { sessionUpdate: "usage_update", used: 1200, size: 120000 });
  // The session moves to another model during its first turn (an adapter reconciling a switch).
  session.prompts = (session.prompts ?? 0) + 1;
  if (scenario === "switch_mid_turn" && session.prompts === 1) {
    await update(client, sessionId, { sessionUpdate: "config_option_update", configOptions: [{ ...modelOption, currentValue: "fake-model-b" }] });
    await update(client, sessionId, { sessionUpdate: "usage_update", used: 900, size: 64000 });
  }
  return { stopReason: "end_turn", usage: { totalTokens: 1500, inputTokens: 1200, outputTokens: 300, cachedReadTokens: 100, thoughtTokens: 40 } };
}

function hangWithGrandchild() {
  const grandchild = spawn(process.execPath, ["-e", "setInterval(() => {}, 1000)"], { stdio: "ignore" });
  remember("grandchildPid", grandchild.pid);
  return new Promise(() => {});
}

function waitForCancel(session) {
  return new Promise((resolve) => {
    session.onCancel = () => resolve({ stopReason: "cancelled" });
  });
}

/** Started as its own login program (`login_program`): a grandchild, then it waits for the browser forever. */
if (process.argv.includes("--login")) {
  const grandchild = spawn(process.execPath, ["-e", "setInterval(() => {}, 1000)"], { stdio: "ignore" });
  remember("loginGrandchildPid", grandchild.pid);
  setInterval(() => {}, 1000);
}

/** The login methods of the sign-in scenarios; `terminal` ones only when the client offers to run them (ACP auth.terminal). */
function authMethodsFor(clientCapabilities) {
  if (scenario === "login_program" && clientCapabilities?.auth?.terminal === true) return [{ type: "terminal", id: "login", name: "Fake login", args: ["--login"] }];
  if (scenario === "login_agent") return [{ id: "browser", name: "Fake browser login" }];
  return [];
}

/** A session this agent made in an earlier process; any other ID is unknown to it. */
function reopen(key, context) {
  remember(key, context.params);
  if (!context.params.sessionId.startsWith("fake-session-")) throw RequestError.resourceNotFound(context.params.sessionId);
  sessions.set(context.params.sessionId, { cwd: context.params.cwd, onCancel: null });
  return { configOptions: [modelOption] };
}

agent({ name: "fake-acp-agent" })
  .onRequest(methods.agent.initialize, (context) => {
    remember("initialize", context.params);
    // An adapter whose program can't run: it exits before it answers.
    if (scenario === "exit_before_initialize") process.exit(4);
    remember("environmentNames", Object.keys(process.env).sort());
    // `initialize_auth_required`: an adapter that refuses even to start without a login.
    if (scenario === "initialize_auth_required") throw RequestError.authRequired();
    // `auth_status_none` and `auth_status_signed_in`: like Claude's adapter, the agent announces
    // the `authStatus` extension, opens sessions either way, and pushes its login after
    // `initialize`, from a check of its own that nothing waits for.
    const authStatus = scenario === "auth_status_none" ? { kind: "none", label: "Not logged in" } : scenario === "auth_status_signed_in" ? { kind: "subscription", label: "Fake plan" } : null;
    if (authStatus !== null) setTimeout(() => { void context.client.notify("_auth/status_update", { authStatus }); }, 100);
    return {
      protocolVersion: PROTOCOL_VERSION,
      // `unchecked_identity`: an agent that reports free text, with a fictional token and path, as its name and version.
      agentInfo: scenario === "unchecked_identity"
        ? { name: "Bearer dmwm_fictionaltoken0123456789", title: "Fake agent", version: "see /home/fictional/agent.log" }
        : { name: "fake-agent", title: "Fake agent", version: "0.0.1" },
      agentCapabilities: {
        promptCapabilities: { image: false, audio: false, embeddedContext: true },
        mcpCapabilities: { http: scenario !== "stdio_mcp", sse: false },
        ...(authStatus === null ? {} : { _meta: { authStatus: {} } }),
        // Its own sign-out, as both carried adapters announce one; `no_logout` announces none.
        ...(scenario === "no_logout" ? {} : { auth: { logout: {} } }),
        // `resumable` reopens a session with session/resume, `loadable` with session/load; others neither.
        ...(scenario === "loadable" ? { loadSession: true } : {}),
        ...(scenario === "resumable" ? { sessionCapabilities: { resume: {} } } : {}),
        // `slow_close` answers session/close after a while, as an agent ending its work does.
        ...(scenario === "slow_close" ? { sessionCapabilities: { close: {} } } : {}),
      },
      authMethods: authMethodsFor(context.params.clientCapabilities),
    };
  })
  // `login_agent`: the login in the browser never finishes.
  .onRequest(methods.agent.authenticate, () => { remember("authenticate", true); return new Promise(() => {}); })
  // Its sign-out records which login folder it was started with (FAKE_AGENT_HOME, its profile
  // variable in the tests that set one), `logout_hangs` never ends, and `logout_crashes` ends its process midway.
  .onRequest(methods.agent.logout, () => {
    remember("logout", { home: process.env.FAKE_AGENT_HOME ?? null });
    if (scenario === "logout_crashes") process.exit(3);
    return scenario === "logout_hangs" ? new Promise(() => {}) : {};
  })
  .onRequest(methods.agent.session.new, (context) => {
    if (scenario === "auth_required") throw RequestError.authRequired();
    if (scenario === "session_new_hangs") return hangWithGrandchild();
    // A session refused as codex-acp passes on its program's refusal, with a fictional DMW token and a local path in it.
    if (scenario === "session_new_refused") {
      throw RequestError.internalError({ details: "thread/start failed: invalid configuration (mcp_servers.dmw: Bearer dmwm_fictionaltoken0123456789, /home/someone/.codex/config.toml)" });
    }
    remember("newSession", context.params);
    const sessionId = `fake-session-${sessions.size + 1}`;
    sessions.set(sessionId, { cwd: context.params.cwd, onCancel: null });
    // An agent that names no model: the turn runs on its default model, ID unknown.
    if (scenario === "permission_modes" || scenario === "permission_mode_fallback") return { sessionId, configOptions: [modelOption, modeOption] };
    if (scenario === "reasoning_efforts") return { sessionId, configOptions: [modelOption, effortOption] };
    // The provider released an LLM since the agent's last session.
    if (scenario === "model_released") return { sessionId, configOptions: [{ ...modelOption, options: [...modelOption.options, { value: "fake-model-c", name: "Fake model C" }] }] };
    // `unchecked_identity`: the current model is free text, not a model ID.
    if (scenario === "unchecked_identity") return { sessionId, configOptions: [{ ...modelOption, currentValue: "Bearer dmwm_fictionaltoken0123456789" }] };
    return { sessionId, configOptions: scenario === "no_model_option" ? [] : [modelOption] };
  })
  .onRequest(methods.agent.session.close, async () => {
    await new Promise((resolve) => { setTimeout(resolve, 400); });
    return {};
  })
  .onRequest(methods.agent.session.resume, (context) => reopen("resumeSession", context))
  .onRequest(methods.agent.session.load, async (context) => {
    // A load replays the conversation as updates before it answers.
    await update(context.client, context.params.sessionId, { sessionUpdate: "agent_message_chunk", messageId: "replayed", content: { type: "text", text: "replayed earlier answer" } });
    return reopen("loadSession", context);
  })
  .onRequest(methods.agent.session.setConfigOption, (context) => {
    remember("setConfigOption", context.params);
    if (scenario === "set_config_hangs") return hangWithGrandchild();
    if (scenario === "reasoning_efforts") {
      const session = sessions.get(context.params.sessionId);
      if (context.params.configId === modelOption.id) session.model = context.params.value;
      if (context.params.configId === effortOption.id) session.effort = context.params.value;
      return { configOptions: [{ ...modelOption, currentValue: session.model ?? modelOption.currentValue }, { ...effortOption, currentValue: session.effort ?? effortOption.currentValue }] };
    }
    // `permission_mode_fallback`: the agent takes the request and stays in its manual mode, as Claude Code's Auto does
    // for an LLM without it.
    if (context.params.configId === modeOption.id) return { configOptions: [modelOption, { ...modeOption, currentValue: scenario === "permission_mode_fallback" ? modeOption.currentValue : context.params.value }] };
    if (context.params.configId !== modelOption.id) return { configOptions: [modelOption] };
    // An agent may select the model under an ID of its own, as some resolve aliases.
    const selected = scenario === "model_alias" ? `${context.params.value}-2026-10` : context.params.value;
    return { configOptions: [{ ...modelOption, currentValue: selected }] };
  })
  .onRequest(methods.agent.session.prompt, (context) => {
    const session = sessions.get(context.params.sessionId);
    remember("prompt", context.params.prompt);
    if (scenario === "reasoning_efforts") remember("promptSelection", { model: session.model ?? modelOption.currentValue, effort: session.effort ?? effortOption.currentValue });
    if (scenario === "hang") return hangWithGrandchild();
    if (scenario === "honour_cancel") return waitForCancel(session);
    if (scenario === "crash") process.exit(3);
    if (scenario === "prompt_auth_required") throw RequestError.authRequired();
    // `prompt_401_text`: a failure whose words look like a login problem, without ACP's auth_required code.
    if (scenario === "prompt_401_text") throw RequestError.internalError({ details: "401 Unauthorized" });
    if (scenario === "prompt_auth_required_late") return new Promise((_resolve, reject) => { setTimeout(() => { reject(RequestError.authRequired()); }, 500); });
    // A provider refusal as an adapter passes it on, with a fictional key and a local path in it.
    if (scenario === "prompt_usage_limit") {
      throw RequestError.internalError({ details: "You've hit your usage limit (key sk-fictional0123456789abcd, C:\\Users\\someone\\config.toml)." });
    }
    // After its answer, while no turn runs, the session moves to model B (R3-3).
    if (scenario === "idle_switch" && (session.prompts ?? 0) === 0) {
      setTimeout(() => {
        void update(context.client, context.params.sessionId, { sessionUpdate: "config_option_update", configOptions: [{ ...modelOption, currentValue: "fake-model-b" }] }).then(() => {
          remember("sentIdleModel", "fake-model-b");
        });
      }, 200);
    }
    return completeTurn(context.client, context.params.sessionId, session);
  })
  .onNotification(methods.agent.session.cancel, (context) => {
    remember("cancelled", true);
    sessions.get(context.params.sessionId)?.onCancel?.();
  })
  .connect(ndJsonStream(Writable.toWeb(process.stdout), Readable.toWeb(process.stdin)));

process.stdin.on("end", () => process.exit(0));
