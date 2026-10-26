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

agent({ name: "fake-acp-agent" })
  .onRequest(methods.agent.initialize, (context) => {
    remember("initialize", context.params);
    remember("environmentNames", Object.keys(process.env).sort());
    return {
      protocolVersion: PROTOCOL_VERSION,
      agentInfo: { name: "fake-agent", title: "Fake agent", version: "0.0.1" },
      agentCapabilities: {
        promptCapabilities: { image: false, audio: false, embeddedContext: true },
        mcpCapabilities: { http: scenario !== "stdio_mcp", sse: false },
      },
      authMethods: [],
    };
  })
  .onRequest(methods.agent.session.new, (context) => {
    if (scenario === "auth_required") throw RequestError.authRequired();
    remember("newSession", context.params);
    const sessionId = `fake-session-${sessions.size + 1}`;
    sessions.set(sessionId, { cwd: context.params.cwd, onCancel: null });
    return { sessionId, configOptions: [modelOption] };
  })
  .onRequest(methods.agent.session.setConfigOption, (context) => {
    remember("setConfigOption", context.params);
    return { configOptions: [{ ...modelOption, currentValue: context.params.value }] };
  })
  .onRequest(methods.agent.session.prompt, (context) => {
    const session = sessions.get(context.params.sessionId);
    remember("prompt", context.params.prompt);
    if (scenario === "hang") return hangWithGrandchild();
    if (scenario === "honour_cancel") return waitForCancel(session);
    if (scenario === "crash") process.exit(3);
    if (scenario === "prompt_auth_required") throw RequestError.authRequired();
    // A provider refusal as an adapter passes it on, with a fictional key and a local path in it.
    if (scenario === "prompt_usage_limit") {
      throw RequestError.internalError({ details: "You've hit your usage limit (key sk-fictional0123456789abcd, C:\\Users\\someone\\config.toml)." });
    }
    return completeTurn(context.client, context.params.sessionId, session);
  })
  .onNotification(methods.agent.session.cancel, (context) => {
    remember("cancelled", true);
    sessions.get(context.params.sessionId)?.onCancel?.();
  })
  .connect(ndJsonStream(Writable.toWeb(process.stdout), Readable.toWeb(process.stdin)));

process.stdin.on("end", () => process.exit(0));
