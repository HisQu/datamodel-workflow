import http from "node:http";
import type { AddressInfo } from "node:net";

/** One scripted answer of the fake provider. */
export type FakeProviderAnswer =
  | { readonly kind: "stream"; readonly chunks: readonly object[] }
  | { readonly kind: "error"; readonly status: number; readonly errorType: string; readonly headers?: Record<string, string> };

export interface ReceivedRequest {
  readonly method: string;
  readonly path: string;
  readonly authorization: string | undefined;
  readonly body: Record<string, unknown>;
}

/**
 * A local OpenAI-compatible server for tests: lists `fake-model` at `GET /v1/models` and
 * answers `POST /v1/chat/completions` from a script, streaming server-sent events. It never
 * forwards anything anywhere.
 */
export class FakeOpenAiServer {
  readonly received: ReceivedRequest[] = [];
  private answers: FakeProviderAnswer[] = [];
  private readonly server = http.createServer((request, response) => { this.handle(request, response); });

  async start(): Promise<string> {
    await new Promise<void>((resolve) => this.server.listen(0, "127.0.0.1", resolve));
    const { port } = this.server.address() as AddressInfo;
    return `http://127.0.0.1:${port}/v1`;
  }

  script(...answers: FakeProviderAnswer[]): void {
    this.answers = [...answers];
  }

  async stop(): Promise<void> {
    await new Promise<void>((resolve) => this.server.close(() => { resolve(); }));
  }

  private handle(request: http.IncomingMessage, response: http.ServerResponse): void {
    let text = "";
    request.on("data", (chunk: Buffer) => { text += chunk.toString("utf8"); });
    request.on("end", () => {
      this.received.push({
        method: request.method ?? "GET",
        path: request.url ?? "",
        authorization: request.headers.authorization,
        body: text === "" ? {} : (JSON.parse(text) as Record<string, unknown>),
      });
      if (request.method === "GET" && (request.url ?? "").endsWith("/models")) {
        response.writeHead(200, { "Content-Type": "application/json" });
        response.end(JSON.stringify({ object: "list", data: [{ id: "fake-model", object: "model", created: 1_800_000_000, owned_by: "fictional" }] }));
        return;
      }
      const answer = this.answers.shift();
      if (answer === undefined) {
        response.writeHead(500, { "Content-Type": "application/json" });
        response.end(JSON.stringify({ error: { message: "no scripted answer", type: "server_error" } }));
        return;
      }
      if (answer.kind === "error") {
        response.writeHead(answer.status, { "Content-Type": "application/json", ...answer.headers });
        response.end(JSON.stringify({ error: { message: "fictional provider error", type: answer.errorType } }));
        return;
      }
      response.writeHead(200, { "Content-Type": "text/event-stream" });
      for (const chunk of answer.chunks) response.write(`data: ${JSON.stringify(chunk)}\n\n`);
      response.end("data: [DONE]\n\n");
    });
  }
}

const base = { id: "fake-completion", object: "chat.completion.chunk", created: 1_800_000_000, model: "fake-model" };

export function textChunks(text: string, usage = { prompt_tokens: 50, completion_tokens: 10 }): object[] {
  return [
    { ...base, choices: [{ index: 0, delta: { role: "assistant", content: text }, finish_reason: null }] },
    { ...base, choices: [{ index: 0, delta: {}, finish_reason: "stop" }] },
    { ...base, choices: [], usage: { ...usage, total_tokens: usage.prompt_tokens + usage.completion_tokens, prompt_tokens_details: { cached_tokens: 5 } } },
  ];
}

export function toolCallChunks(callId: string, toolName: string, argumentParts: readonly string[]): object[] {
  return [
    { ...base, choices: [{ index: 0, delta: { role: "assistant", tool_calls: [{ index: 0, id: callId, type: "function", function: { name: toolName, arguments: argumentParts[0] ?? "" } }] }, finish_reason: null }] },
    ...argumentParts.slice(1).map((part) => ({ ...base, choices: [{ index: 0, delta: { tool_calls: [{ index: 0, function: { arguments: part } }] }, finish_reason: null }] })),
    { ...base, choices: [{ index: 0, delta: {}, finish_reason: "tool_calls" }] },
    { ...base, choices: [], usage: { prompt_tokens: 40, completion_tokens: 8, total_tokens: 48 } },
  ];
}
