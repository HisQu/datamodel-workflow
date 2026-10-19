// The one place that knows the `openai` package (NFR-12); used with a base URL, so it
// speaks to any OpenAI-compatible provider (connector.md CN-6).
import OpenAI from "openai";

export type ChatMessage = OpenAI.Chat.Completions.ChatCompletionMessageParam;

export interface ChatFunctionTool {
  readonly name: string;
  readonly description: string;
  readonly parameters: Record<string, unknown>;
}

export interface ChatRequest {
  readonly model: string;
  readonly messages: readonly ChatMessage[];
  readonly tools: readonly ChatFunctionTool[];
}

export interface RequestedToolCall {
  readonly id: string;
  readonly name: string;
  readonly argumentsText: string;
}

export interface ChatTokenUsage {
  readonly promptTokens: number | null;
  readonly completionTokens: number | null;
  readonly cachedPromptTokens: number | null;
  readonly reasoningTokens: number | null;
}

export interface ChatCompletionOutcome {
  readonly text: string;
  readonly toolCalls: readonly RequestedToolCall[];
  readonly finishReason: string | null;
  readonly usage: ChatTokenUsage | null;
}

export interface ChatStreamObserver {
  /** The first byte of provider output arrived (provider contact `confirmed`). */
  onFirstOutput(): void;
  onTextDelta(text: string): void;
}

/** A provider's refusal: its status and error type, never its body (CN-6). */
export class ProviderHttpError extends Error {
  constructor(
    readonly status: number,
    readonly errorType: string | null,
    readonly retryAfterSeconds: number | null,
  ) {
    super(`The provider answered ${status}.`);
  }
}

export class ProviderUnreachableError extends Error {}

export interface ChatCompletionsClient {
  complete(request: ChatRequest, observer: ChatStreamObserver, signal: AbortSignal): Promise<ChatCompletionOutcome>;
  /** The provider's `GET /models`, model IDs only (CN-4). */
  listModels(signal: AbortSignal): Promise<string[]>;
}

/** A client for one request; the key is held only for its lifetime (CN-9). */
export function createOpenAiCompatibleClient(baseUrl: string, apiKey: string): ChatCompletionsClient {
  const client = new OpenAI({ apiKey, baseURL: baseUrl, maxRetries: 0, organization: null, project: null });
  return {
    async complete(request, observer, signal) {
      let stream;
      try {
        stream = await client.chat.completions.create(
          {
            model: request.model,
            messages: [...request.messages],
            stream: true,
            stream_options: { include_usage: true },
            ...(request.tools.length > 0
              ? { tools: request.tools.map((tool) => ({ type: "function" as const, function: { ...tool } })) }
              : {}),
          },
          { signal },
        );
      } catch (error) {
        throw translateError(error);
      }
      return await collectStream(stream, observer).catch((error: unknown) => {
        throw translateError(error);
      });
    },
    async listModels(signal) {
      try {
        const modelIds: string[] = [];
        for await (const model of client.models.list({ signal })) modelIds.push(model.id);
        return modelIds;
      } catch (error) {
        throw translateError(error);
      }
    },
  };
}

async function collectStream(
  stream: AsyncIterable<OpenAI.Chat.Completions.ChatCompletionChunk>,
  observer: ChatStreamObserver,
): Promise<ChatCompletionOutcome> {
  let text = "";
  let finishReason: string | null = null;
  let usage: ChatTokenUsage | null = null;
  let sawOutput = false;
  const toolCalls = new Map<number, { id: string; name: string; argumentsText: string }>();
  for await (const chunk of stream) {
    if (!sawOutput) {
      sawOutput = true;
      observer.onFirstOutput();
    }
    if (chunk.usage) usage = tokenUsage(chunk.usage);
    for (const choice of chunk.choices) {
      const delta = choice.delta;
      if (typeof delta.content === "string" && delta.content !== "") {
        text += delta.content;
        observer.onTextDelta(delta.content);
      }
      for (const call of delta.tool_calls ?? []) {
        const existing = toolCalls.get(call.index) ?? { id: "", name: "", argumentsText: "" };
        toolCalls.set(call.index, {
          id: call.id ?? existing.id,
          name: existing.name + (call.function?.name ?? ""),
          argumentsText: existing.argumentsText + (call.function?.arguments ?? ""),
        });
      }
      if (choice.finish_reason !== null) finishReason = choice.finish_reason;
    }
  }
  return { text, toolCalls: [...toolCalls.values()], finishReason, usage };
}

function tokenUsage(usage: OpenAI.Completions.CompletionUsage): ChatTokenUsage {
  return {
    promptTokens: usage.prompt_tokens,
    completionTokens: usage.completion_tokens,
    cachedPromptTokens: usage.prompt_tokens_details?.cached_tokens ?? null,
    reasoningTokens: usage.completion_tokens_details?.reasoning_tokens ?? null,
  };
}

function translateError(error: unknown): Error {
  if (error instanceof OpenAI.APIUserAbortError) return error;
  if (error instanceof OpenAI.APIConnectionError) return new ProviderUnreachableError(error.message);
  if (error instanceof OpenAI.APIError && typeof error.status === "number") {
    const headers = error.headers as Headers | undefined;
    const retryAfter = headers?.get("retry-after") ?? null;
    const retryAfterSeconds = retryAfter === null ? null : Number.parseFloat(retryAfter);
    return new ProviderHttpError(
      error.status,
      error.type ?? null,
      retryAfterSeconds !== null && Number.isFinite(retryAfterSeconds) ? retryAfterSeconds : null,
    );
  }
  return error instanceof Error ? error : new Error(String(error));
}
