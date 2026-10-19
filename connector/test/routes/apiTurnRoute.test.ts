import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import type { DmwToolClient } from "../../src/mcp/dmwToolClient.js";
import type { InputBlock, ProgressEvent, TurnStart } from "../../src/protocol/messages.js";
import { LocalFirstApiKeyResolver } from "../../src/secrets/apiKeyResolver.js";
import { ApiSessionStore } from "../../src/routes/api/apiSessionStore.js";
import { ApiTurnRoute } from "../../src/routes/api/apiTurnRoute.js";
import { createOpenAiCompatibleClient } from "../../src/routes/api/chatCompletionsClient.js";
import { TurnResultBuilder } from "../../src/turns/turnResultBuilder.js";
import { FakeOpenAiServer, textChunks, toolCallChunks } from "../fakes/fakeOpenAiServer.js";
import { turnStartMessage } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

const provider = new FakeOpenAiServer();
let baseUrl = "";

beforeAll(async () => {
  baseUrl = await provider.start();
});

afterAll(async () => {
  await provider.stop();
});

const input: InputBlock[] = [
  { purpose: "agent_instructions", text: "You help with a fictional corpus." },
  { purpose: "step_prompt", text: "Find the person in document doc-1." },
];

function fakeTools(calls: string[]): DmwToolClient {
  return {
    listTools: () =>
      Promise.resolve([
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
  const configuration = parseConfiguration(
    `
[api_routes.local]
base_url = "${baseUrl}"
key = "fictional-key"
models = ["fake-model"]

[limits]
maximum_rate_limit_retries = 1
`,
    "test.toml",
  );
  const keys = new InMemorySecretStore();
  keys.write("fictional-key", "fictional-key-value-not-real");
  const toolCalls: string[] = [];
  const route = new ApiTurnRoute({
    configuration,
    sessions,
    apiKeys: new LocalFirstApiKeyResolver(keys),
    createChatClient: createOpenAiCompatibleClient,
    connectTools: () => Promise.resolve(fakeTools(toolCalls)),
  });
  const run = async (overrides: Partial<TurnStart> = {}) => {
    const message = turnStartMessage({ route: { kind: "api_key", route_id: "local", model_id: "fake-model" }, input, ...overrides });
    const result = new TurnResultBuilder(message.payload);
    const progress: ProgressEvent[] = [];
    await route.run({
      turn: message.payload,
      startMessageId: message.message_id,
      result,
      stopSignal: new AbortController().signal,
      events: {
        progress: (event) => progress.push(event),
        beforeProviderContact: () => Promise.resolve(),
        providerOutputArrived: () => { result.raiseProviderContact("confirmed"); },
      },
    });
    return { finished: result.build(), progress, message };
  };
  return { run, toolCalls, sessions };
}

describe("the API-key route against a fake OpenAI-compatible server", () => {
  it("streams, bridges tool calls to DMW's tools and records usage per request", async () => {
    provider.received.length = 0;
    provider.script(
      { kind: "stream", chunks: toolCallChunks("call_1", "read_source_text", ['{"reference":', '"doc-1"}']) },
      { kind: "stream", chunks: textChunks("The person is Gerold Erdacht.") },
    );
    const test = setUp();
    const { finished, progress } = await test.run();

    expect(finished).toMatchObject({ outcome: "completed", stop_reason: "end_turn", provider_contact: "confirmed", agent_messages: ["The person is Gerold Erdacht."] });
    expect(test.toolCalls).toEqual(['read_source_text:{"reference":"doc-1"}']);
    expect(finished.local_tool_calls).toEqual([]);
    expect(finished.usage.records).toHaveLength(2);
    expect(finished.usage.records[1]).toMatchObject({ route_kind: "api_key", input_tokens: 50, output_tokens: 10, cached_input_tokens: 5, cost: null, source: "provider_reported" });
    expect(finished.usage.total).toMatchObject({ input_tokens: 90, output_tokens: 18, cost: null });
    expect(progress.some((event) => event.kind === "tool_call" && event.status === "completed")).toBe(true);

    const [first, second] = provider.received;
    expect(first?.authorization).toBe("Bearer fictional-key-value-not-real");
    expect(first?.body).toMatchObject({ model: "fake-model", stream: true, stream_options: { include_usage: true } });
    expect(first?.body["messages"]).toEqual([
      { role: "system", content: "You help with a fictional corpus." },
      { role: "user", content: "Find the person in document doc-1." },
    ]);
    expect((first?.body["tools"] as { function: { name: string } }[]).map((tool) => tool.function.name)).toEqual(["read_source_text"]);
    expect((second?.body["messages"] as { role: string }[]).map((message) => message.role)).toEqual(["system", "user", "assistant", "tool"]);
  });

  it("continues a session from the history it keeps in memory", async () => {
    provider.received.length = 0;
    provider.script({ kind: "stream", chunks: textChunks("First.") }, { kind: "stream", chunks: textChunks("Second.") });
    const test = setUp();
    const { message } = await test.run({ agent_session: { mode: "fresh", key: "0192f0d0-5555-7000-8000-00000000aaaa" } });
    const followUp: InputBlock[] = [{ purpose: "pending_messages", text: "#43 Ada: and the place?" }];
    const { finished } = await test.run({
      agent_session: { mode: "continue", key: message.payload.agent_session.key },
      input: followUp,
      mcp: null,
    });
    expect(finished).toMatchObject({ outcome: "completed", session_use: "continued", agent_messages: ["Second."] });
    expect((provider.received[1]?.body["messages"] as { role: string; content: string }[]).map((entry) => entry.role)).toEqual([
      "system", "user", "assistant", "user",
    ]);
  });

  it("retries a 429 after Retry-After within its limit", async () => {
    provider.script(
      { kind: "error", status: 429, errorType: "rate_limit_exceeded", headers: { "Retry-After": "0" } },
      { kind: "stream", chunks: textChunks("After waiting.") },
    );
    const { finished } = await setUp().run();
    expect(finished).toMatchObject({ outcome: "completed", agent_messages: ["After waiting."] });
  });

  it("gives up on 429 after the allowed retries", async () => {
    const limited = { kind: "error" as const, status: 429, errorType: "rate_limit_exceeded", headers: { "Retry-After": "0" } };
    provider.script(limited, limited);
    const { finished } = await setUp().run();
    expect(finished).toMatchObject({ outcome: "failed", provider_contact: "possible", problem: { code: "provider_rate_limited" } });
  });

  it("maps a refused key and other provider errors without the provider's body", async () => {
    provider.script({ kind: "error", status: 401, errorType: "invalid_api_key" });
    expect((await setUp().run()).finished.problem).toMatchObject({ code: "provider_authentication_failed", status: 502 });

    provider.script({ kind: "error", status: 500, errorType: "server_error" });
    const { finished } = await setUp().run();
    expect(finished.problem).toMatchObject({ code: "provider_request_failed", details: { provider_status: 500, provider_error_type: "server_error" } });
    expect(JSON.stringify(finished)).not.toContain("fictional provider error");
  });

  it("stops at the turn's maximum tool rounds, keeping the history valid", async () => {
    provider.received.length = 0;
    provider.script(
      { kind: "stream", chunks: toolCallChunks("call_1", "read_source_text", ["{}"]) },
      { kind: "stream", chunks: toolCallChunks("call_2", "read_source_text", ["{}"]) },
    );
    const test = setUp();
    const { finished } = await test.run({ limits: { timeout_seconds: 60, maximum_tool_rounds: 1 }, agent_session: { mode: "fresh", key: "0192f0d0-5555-7000-8000-00000000bbbb" } });
    expect(finished).toMatchObject({ outcome: "completed", stop_reason: "max_turn_requests" });
    expect(test.toolCalls).toHaveLength(1);
    const history = test.sessions.get("0192f0d0-5555-7000-8000-00000000bbbb")?.history ?? [];
    expect(history.at(-1)).toMatchObject({ role: "tool", tool_call_id: "call_2" });
  });
});
