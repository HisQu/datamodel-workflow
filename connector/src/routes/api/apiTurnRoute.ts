import { setTimeout as sleep } from "node:timers/promises";

import type { ConnectorConfiguration } from "../../config/loadConfiguration.js";
import type { DmwToolClient, DmwToolClientFactory } from "../../mcp/dmwToolClient.js";
import type { ApiKeyRoute, StopReason, TurnStart } from "../../protocol/messages.js";
import { createProblem, type ConnectorProblemCode } from "../../protocol/problems.js";
import type { ApiKeyResolver } from "../../secrets/apiKeyResolver.js";
import { stopReasonOf, type TurnExecution, type TurnRoute } from "../turnRoute.js";
import type { ApiLiveSession, ApiSessionStore } from "./apiSessionStore.js";
import {
  ProviderHttpError,
  ProviderUnreachableError,
  type ChatCompletionOutcome,
  type ChatCompletionsClient,
  type ChatFunctionTool,
  type ChatMessage,
  type ChatRequest,
} from "./chatCompletionsClient.js";

export type ChatClientFactory = (baseUrl: string, apiKey: string) => ChatCompletionsClient;

export interface ApiTurnRouteDependencies {
  readonly configuration: ConnectorConfiguration;
  readonly sessions: ApiSessionStore;
  readonly apiKeys: ApiKeyResolver;
  readonly createChatClient: ChatClientFactory;
  readonly connectTools: DmwToolClientFactory;
}

const finishReasonToStopReason: Readonly<Record<string, Exclude<StopReason, "cancelled">>> = {
  stop: "end_turn",
  length: "max_tokens",
  content_filter: "refusal",
};

class TurnStoppedError extends Error {}

/** Runs a turn with the user's own API key through an OpenAI-compatible API (CN-6). */
export class ApiTurnRoute implements TurnRoute {
  constructor(private readonly dependencies: ApiTurnRouteDependencies) {}

  async run(execution: TurnExecution): Promise<void> {
    const { turn, result } = execution;
    const route = turn.route as ApiKeyRoute;
    const routeConfiguration = this.dependencies.configuration.api_routes[route.route_id];
    const session = this.sessionFor(turn, route);
    if (routeConfiguration === undefined || session === undefined) {
      this.fail(execution, "agent_session_unavailable", "The API-key session ended before the turn started.");
      return;
    }
    result.setAgent({ name: route.route_id, version: null, model_id: route.model_id });
    const historyBefore = session.history.length;
    session.busy = true;
    session.history.push(...turnMessages(turn));
    let tools: DmwToolClient | null = null;
    let completed = false;
    try {
      tools = await this.dependencies.connectTools(session.mcp);
      const allowed = new Set(turn.tools.dmw);
      const functionTools: ChatFunctionTool[] = (await tools.listTools())
        .filter((tool) => allowed.has(tool.name))
        .map((tool) => ({ name: tool.name, description: tool.description, parameters: tool.inputSchema }));
      await this.toolLoop(execution, session, routeConfiguration.base_url, routeConfiguration.key, functionTools, tools);
      completed = true;
    } catch (error) {
      this.concludeFromError(execution, error);
    } finally {
      await tools?.close().catch(() => undefined);
      session.busy = false;
      // A turn that did not complete leaves no half-answered history behind.
      if (!completed) session.history.length = historyBefore;
      if (turn.agent_session.mode === "isolated") await this.dependencies.sessions.close(session.key);
    }
  }

  private sessionFor(turn: TurnStart, route: ApiKeyRoute): ApiLiveSession | undefined {
    if (turn.agent_session.mode === "continue") return this.dependencies.sessions.get(turn.agent_session.key);
    if (turn.mcp === null) return undefined;
    const session: ApiLiveSession = {
      key: turn.agent_session.key,
      routeId: route.route_id,
      profileName: turn.permission_profile,
      skillServers: [...turn.tools.skill_servers],
      mcp: turn.mcp,
      history: [],
      busy: false,
    };
    this.dependencies.sessions.add(session);
    return session;
  }

  private async toolLoop(
    execution: TurnExecution,
    session: ApiLiveSession,
    baseUrl: string,
    keyName: string,
    functionTools: readonly ChatFunctionTool[],
    tools: DmwToolClient,
  ): Promise<void> {
    const { turn, result, events, stopSignal } = execution;
    const model = (turn.route as ApiKeyRoute).model_id;
    for (let round = 0; ; round += 1) {
      const outcome = await this.requestWithRateLimitRetries(execution, baseUrl, keyName, {
        model,
        messages: session.history,
        tools: functionTools,
      }, `round-${round}`);
      session.history.push(assistantMessage(outcome));
      if (outcome.toolCalls.length === 0) {
        const stopReason = finishReasonToStopReason[outcome.finishReason ?? "stop"] ?? "end_turn";
        result.conclude({ outcome: "completed", stopReason });
        return;
      }
      if (round + 1 > turn.limits.maximum_tool_rounds) {
        // Every requested call gets an answer, so the history stays valid for the next turn.
        for (const call of outcome.toolCalls) {
          session.history.push({ role: "tool", tool_call_id: call.id, content: "Not run: the turn reached its tool round limit." });
        }
        result.conclude({ outcome: "completed", stopReason: "max_turn_requests" });
        return;
      }
      for (const call of outcome.toolCalls) {
        if (stopSignal.aborted) throw new TurnStoppedError();
        events.progress({ kind: "tool_call", tool_call_id: call.id, title: call.name, tool_kind: "other", status: "in_progress" });
        const toolResult = await tools.callTool(call.name, parseArguments(call.argumentsText), stopSignal);
        events.progress({ kind: "tool_call", tool_call_id: call.id, title: call.name, tool_kind: "other", status: toolResult.isError ? "failed" : "completed" });
        session.history.push({ role: "tool", tool_call_id: call.id, content: toolResult.text });
      }
    }
  }

  /** 429 is retried after `Retry-After`, at most `maximum_rate_limit_retries` times (CN-6). */
  private async requestWithRateLimitRetries(
    execution: TurnExecution,
    baseUrl: string,
    keyName: string,
    request: ChatRequest,
    messageKey: string,
  ): Promise<ChatCompletionOutcome> {
    const { result, events, stopSignal } = execution;
    const limits = this.dependencies.configuration.limits;
    for (let retry = 0; ; retry += 1) {
      if (stopSignal.aborted) throw new TurnStoppedError();
      const apiKey = await this.dependencies.apiKeys.resolveApiKey(keyName);
      if (apiKey === null) throw new MissingKeyError();
      await events.beforeProviderContact();
      result.raiseProviderContact("possible");
      try {
        const outcome = await this.dependencies.createChatClient(baseUrl, apiKey).complete(
          request,
          {
            onFirstOutput: () => { events.providerOutputArrived(); },
            onTextDelta: (text) => {
              const index = result.appendMessageText(messageKey, text);
              events.progress({ kind: "message_delta", message_index: index, text });
            },
          },
          stopSignal,
        );
        this.recordUsage(execution, baseUrl, outcome);
        return outcome;
      } catch (error) {
        if (!(error instanceof ProviderHttpError) || error.status !== 429 || retry >= limits.maximum_rate_limit_retries) throw error;
        const waitSeconds = error.retryAfterSeconds ?? limits.rate_limit_fallback_wait_seconds;
        try {
          await sleep(waitSeconds * 1000, undefined, { signal: stopSignal });
        } catch {
          throw new TurnStoppedError();
        }
      }
    }
  }

  private recordUsage(execution: TurnExecution, baseUrl: string, outcome: ChatCompletionOutcome): void {
    const agent = execution.result.agentRan;
    execution.result.addUsageRecord({
      route_kind: "api_key",
      agent_name: null,
      agent_version: null,
      provider: new URL(baseUrl).host,
      model_id: agent.model_id,
      input_tokens: outcome.usage?.promptTokens ?? null,
      output_tokens: outcome.usage?.completionTokens ?? null,
      cached_input_tokens: outcome.usage?.cachedPromptTokens ?? null,
      reasoning_tokens: outcome.usage?.reasoningTokens ?? null,
      // This API reports no cost (CN-6).
      cost: null,
      source: "provider_reported",
    });
  }

  private concludeFromError(execution: TurnExecution, error: unknown): void {
    if (execution.stopSignal.aborted || error instanceof TurnStoppedError) {
      if (stopReasonOf(execution.stopSignal) === "timeout") this.fail(execution, "turn_timed_out", "The turn ran past its time limit.");
      else execution.result.conclude({ outcome: "cancelled" });
    } else if (error instanceof MissingKeyError) {
      // No registry code fits a missing key yet (Q-56).
      this.fail(execution, "agent_unavailable", "The API key of this route is not in the keychain.");
    } else if (error instanceof ProviderHttpError && (error.status === 401 || error.status === 403)) {
      this.fail(execution, "provider_authentication_failed", "The provider refused the key.", { provider_status: error.status });
    } else if (error instanceof ProviderHttpError && error.status === 429) {
      this.fail(execution, "provider_rate_limited", "The provider still limited requests after the allowed retries.");
    } else if (error instanceof ProviderHttpError) {
      this.fail(execution, "provider_request_failed", "The provider refused the request.", {
        provider_status: error.status,
        provider_error_type: error.errorType,
      });
    } else if (error instanceof ProviderUnreachableError) {
      this.fail(execution, "provider_request_failed", "The provider could not be reached.", { provider_status: null });
    } else {
      this.fail(execution, "provider_request_failed", "The request failed on the connector.", { provider_status: null });
    }
  }

  private fail(
    execution: TurnExecution,
    code: ConnectorProblemCode,
    detail: string,
    details: Record<string, string | number | null> = {},
  ): void {
    execution.result.conclude({ outcome: "failed", problem: createProblem(code, detail, execution.startMessageId, details) });
  }
}

class MissingKeyError extends Error {}

/** CN-6: `agent_instructions` is the system message of a new session; the other blocks form one user message. */
export function turnMessages(turn: TurnStart): ChatMessage[] {
  const messages: ChatMessage[] = [];
  const newSession = turn.agent_session.mode !== "continue";
  const instructions = turn.input.filter((block) => block.purpose === "agent_instructions");
  if (newSession && instructions.length > 0) {
    messages.push({ role: "system", content: instructions.map((block) => block.text).join("\n\n") });
  }
  const userBlocks = turn.input.filter((block) => !(newSession && block.purpose === "agent_instructions"));
  if (userBlocks.length > 0) messages.push({ role: "user", content: userBlocks.map((block) => block.text).join("\n\n") });
  return messages;
}

function assistantMessage(outcome: ChatCompletionOutcome): ChatMessage {
  return {
    role: "assistant",
    content: outcome.text === "" ? null : outcome.text,
    ...(outcome.toolCalls.length > 0
      ? {
          tool_calls: outcome.toolCalls.map((call) => ({
            id: call.id,
            type: "function" as const,
            function: { name: call.name, arguments: call.argumentsText },
          })),
        }
      : {}),
  };
}

function parseArguments(argumentsText: string): Record<string, unknown> {
  if (argumentsText.trim() === "") return {};
  try {
    const parsed = JSON.parse(argumentsText) as unknown;
    return parsed !== null && typeof parsed === "object" && !Array.isArray(parsed) ? (parsed as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}
