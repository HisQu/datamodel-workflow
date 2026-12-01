import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { gtaRouteConfigs } from "../../src/gta/gtaRoutes.js";
import type { GtaSidecar } from "../../src/gta/gtaSidecar.js";
import type { DmwToolClient } from "../../src/mcp/dmwToolClient.js";
import type { InputBlock, ProgressEvent, TurnStart } from "../../src/protocol/messages.js";
import { ApiSessionStore } from "../../src/routes/apiKey/apiSessionStore.js";
import { promptCacheKeyOf } from "../../src/gta/gtaRequests.js";
import { ApiTurnRoute } from "../../src/routes/apiKey/apiTurnRoute.js";
import { LocalFirstApiKeyResolver } from "../../src/secrets/apiKeyResolver.js";
import { TurnResultBuilder } from "../../src/routes/turnResultBuilder.js";
import { FakeOpenAiServer, textChunks, toolCallChunks } from "../fakes/fakeOpenAiServer.js";
import { testBox, turnStartMessage } from "../support/fixtures.js";
import { testGtaSidecar, uvIsInstalled } from "../support/gtaTestInstallation.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

/**
 * API-key turns through the real pinned GTA (`gta serve --stdio`) against a local fake
 * OpenAI-compatible provider (ADR-0020). No real key and no real provider are involved.
 */
const provider = new FakeOpenAiServer();
const keys = new InMemorySecretStore();
keys.write("fictional-key", "fictional-key-value-not-real");
const apiKeys = new LocalFirstApiKeyResolver(keys);
let configuration = parseConfiguration("", "test.toml");
let gta: GtaSidecar;

beforeEach(async () => {
  const baseUrl = await provider.start();
  configuration = parseConfiguration(
    `
[api_routes.local]
api = "openai_compatible"
base_url = "${baseUrl}"
key = "fictional-key"
models = ["fake-model"]
`,
    "test.toml",
  );
  gta = testGtaSidecar(() => gtaRouteConfigs(configuration, apiKeys));
});

afterEach(async () => {
  try {
    await gta.stop();
  } finally {
    await provider.stop();
  }
});

const input: InputBlock[] = [
  { purpose: "agent_instructions", text: "You help with a fictional corpus." },
  { purpose: "step_prompt", text: "Find the person in document doc-1." },
];

/** Two allowed DMW tools listed out of name order, and one the turn does not allow. */
function fakeTools(calls: string[]): DmwToolClient {
  return {
    listTools: () =>
      Promise.resolve([
        { name: "search_corpus", description: "Search the corpus.", inputSchema: { type: "object", properties: { query: { type: "string" } } } },
        { name: "read_source_text", description: "Read a document.", inputSchema: { type: "object", properties: { reference: { type: "string" } } } },
        { name: "propose_change_set", description: "Not allowed in this turn.", inputSchema: { type: "object" } },
      ]),
    callTool: (name, argumentsJson) => {
      calls.push(`${name}:${JSON.stringify(argumentsJson)}`);
      return Promise.resolve({ text: '{"text":"Gerold Erdacht, monk."}', isError: false });
    },
    close: () => Promise.resolve(),
  };
}

function setUp(sessions = new ApiSessionStore()) {
  const toolCalls: string[] = [];
  let statusChecks = 0;
  const route = new ApiTurnRoute({
    configuration,
    sessions,
    apiKeys,
    gta,
    connectTools: () => Promise.resolve(fakeTools(toolCalls)),
    routeStatusMayHaveChanged: () => { statusChecks += 1; },
  });
  const run = async (overrides: Partial<TurnStart> = {}) => {
    const message = turnStartMessage({
      route: { kind: "api_key", route_id: "local", model_id: "fake-model" },
      input,
      tools: { dmw: ["read_source_text", "search_corpus"], skill_servers: [], agent_skills: [] },
      ...overrides,
    });
    const result = new TurnResultBuilder(message.payload);
    const progress: ProgressEvent[] = [];
    await route.run({
      turn: message.payload,
      startMessageId: message.message_id,
      box: testBox(),
      result,
      stopSignal: new AbortController().signal,
      events: {
        progress: (event) => progress.push(event),
        beforeProviderContact: () => Promise.resolve(),
        providerOutputArrived: () => { result.raiseProviderContact("confirmed"); },
        agentSessionOpened: () => undefined,
      },
    });
    return { finished: result.build(), progress, message };
  };
  return { run, toolCalls, sessions, statusChecks: () => statusChecks };
}

const chatRequests = () => provider.received.filter((request) => request.method === "POST");
const probeAnswer = { kind: "stream" as const, chunks: toolCallChunks("call_probe", "gta_probe_echo", ['{"value":"ok"}']) };

describe.skipIf(!uvIsInstalled())("the API-key route through GTA", () => {
  it("probes once, streams a turn with a tool call, and records cached-token usage and GTA's identity", async () => {
    provider.received.length = 0;
    provider.script(
      probeAnswer,
      { kind: "stream", chunks: toolCallChunks("call_1", "read_source_text", ['{"reference":', '"doc-1"}']) },
      { kind: "stream", chunks: textChunks("The person is Gerold Erdacht.") },
    );
    const test = setUp();
    const { finished, progress, message } = await test.run({ agent_session: { mode: "fresh", key: "0192f0d0-5555-7000-8000-00000000aaaa" } });

    expect(finished).toMatchObject({ outcome: "completed", stop_reason: "end_turn", provider_contact: "confirmed", agent_messages: ["The person is Gerold Erdacht."] });
    expect(test.toolCalls).toEqual(['read_source_text:{"reference":"doc-1"}']);
    expect(finished.usage.records).toHaveLength(2);
    expect(finished.usage.records[1]).toMatchObject({ route_kind: "api_key", provider: expect.stringMatching(/^127\.0\.0\.1:\d+$/) as string, input_tokens: 50, output_tokens: 10, cached_input_tokens: 5, cost: null, source: "provider_reported" });
    expect(finished.agent).toMatchObject({ name: "local", model_id: "fake-model", gta: { contract_version: "1.2.0" } });
    expect(finished.agent.gta?.revision).toMatch(/^[0-9a-f]{40}$/);
    expect(finished.agent.gta?.environment_digest).toMatch(/^sha256:[0-9a-f]{64}$/);
    expect(progress.some((event) => event.kind === "message_delta")).toBe(true);
    expect(progress.some((event) => event.kind === "tool_call" && event.status === "completed")).toBe(true);
    expect(test.statusChecks()).toBe(1);

    const [probe, first, second] = chatRequests();
    expect(probe?.authorization).toBe("Bearer fictional-key-value-not-real");
    expect((probe?.body["tools"] as { function: { name: string } }[]).map((tool) => tool.function.name)).toEqual(["gta_probe_echo"]);
    expect(first?.body).toMatchObject({ model: "fake-model", stream: true });
    expect(first?.body["messages"]).toEqual([
      { role: "system", content: "You help with a fictional corpus." },
      { role: "user", content: "Find the person in document doc-1." },
    ]);
    // Native tools after the probe saw one, sorted by name so the prompt prefix stays the same.
    expect((first?.body["tools"] as { function: { name: string } }[]).map((tool) => tool.function.name)).toEqual(["read_source_text", "search_corpus"]);
    // DMW's tools have optional properties, so they go out non-strict (Q-96); KISSKI's wire format carries the flag.
    expect((first?.body["tools"] as { function: { strict?: boolean } }[]).map((tool) => tool.function.strict)).toEqual([false, false]);
    expect((second?.body["messages"] as { role: string }[]).map((entry) => entry.role)).toEqual(["system", "user", "assistant", "tool"]);
    expect(promptCacheKeyOf(message.payload.thread_id)).toMatch(/^dmw-[0-9a-f]{32}$/);

    // The next turn of the session: no new probe, the history continues.
    provider.received.length = 0;
    provider.script({ kind: "stream", chunks: textChunks("In Sonstwo.") });
    const followUp = await test.run({
      agent_session: { mode: "continue", key: message.payload.agent_session.key },
      input: [{ purpose: "pending_messages", text: "#43 Ada: and the place?" }],
      mcp: null,
    });
    expect(followUp.finished).toMatchObject({ outcome: "completed", session_use: "continued", agent_messages: ["In Sonstwo."] });
    expect(chatRequests()).toHaveLength(1);
    expect((chatRequests()[0]?.body["messages"] as { role: string }[]).map((entry) => entry.role)).toEqual(["system", "user", "assistant", "tool", "assistant", "user"]);
  }, 60_000);

  it("fails with a typed problem when the credit is used up, and GTA's route status says so", async () => {
    provider.received.length = 0;
    provider.script({ kind: "error", status: 429, errorType: "rate_limit_exceeded", headers: { "x-ratelimit-remaining-day": "0", "ratelimit-reset": "3600" } });
    const { finished } = await setUp().run({ tools: { dmw: [], skill_servers: [], agent_skills: [] } });
    expect(finished).toMatchObject({ outcome: "failed", problem: { code: "provider_insufficient_credits", status: 402, details: { retry_after_seconds: 3600 } } });
    expect(chatRequests()).toHaveLength(1);
    expect((await gta.routesStatus()).find((status) => status.route_id === "local")).toMatchObject({ state: "insufficient_credits" });
    expect(JSON.stringify(finished)).not.toContain("fictional provider error");
  }, 60_000);

  it("ends a response cut off at its output limit as max_tokens, without asking again", async () => {
    provider.received.length = 0;
    const cut = textChunks("A long answer that");
    const stopped = cut.map((chunk) => JSON.parse(JSON.stringify(chunk).replace('"finish_reason":"stop"', '"finish_reason":"length"')) as object);
    provider.script({ kind: "stream", chunks: stopped });
    const { finished } = await setUp().run({ tools: { dmw: [], skill_servers: [], agent_skills: [] } });
    expect(finished).toMatchObject({ outcome: "completed", stop_reason: "max_tokens", agent_messages: ["A long answer that"] });
    expect(finished.usage.records[0]).toMatchObject({ input_tokens: 50, output_tokens: 10 });
    expect(chatRequests()).toHaveLength(1);
  }, 60_000);

  it("maps a refused key without the provider's text", async () => {
    provider.script({ kind: "error", status: 401, errorType: "invalid_api_key" });
    const { finished } = await setUp().run({ tools: { dmw: [], skill_servers: [], agent_skills: [] } });
    expect(finished.problem).toMatchObject({ code: "provider_authentication_failed", status: 502 });
    expect(JSON.stringify(finished)).not.toContain("fictional provider error");
  }, 60_000);

  it("stops at the turn's maximum tool rounds, keeping the history valid", async () => {
    provider.script(
      probeAnswer,
      { kind: "stream", chunks: toolCallChunks("call_1", "read_source_text", ["{}"]) },
      { kind: "stream", chunks: toolCallChunks("call_2", "read_source_text", ["{}"]) },
    );
    const test = setUp();
    const sessionKey = "0192f0d0-5555-7000-8000-00000000bbbb";
    const { finished } = await test.run({ limits: { timeout_seconds: 60, maximum_tool_rounds: 1 }, agent_session: { mode: "fresh", key: sessionKey } });
    expect(finished).toMatchObject({ outcome: "completed", stop_reason: "max_turn_requests" });
    expect(test.toolCalls).toHaveLength(1);
    expect(test.sessions.get(sessionKey)?.history.at(-1)).toMatchObject({ role: "tool", tool_call_id: "call_2" });
  }, 60_000);
});
