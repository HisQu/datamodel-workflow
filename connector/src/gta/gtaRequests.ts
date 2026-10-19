import { createHash } from "node:crypto";

import type { ApiRouteConfiguration } from "../config/generated/connectorConfiguration.js";
import type { GtaCompletionRequest, GtaToolDefinition, GtaToolMode } from "./gtaContract.js";
import { apiKinds } from "./gtaRoutes.js";

/**
 * A Thread's completion request without its messages (ADR-0020): the route's provider and
 * output cap, the tools in the order given, and one prompt cache key for every request of
 * the Thread, so a provider that routes its cache by key keeps them together.
 *
 * Every tool is sent with `strict: false` (Q-96): most of DMW's MCP tools have optional
 * properties, which OpenAI's strict mode would make required. GTA passes it to OpenAI
 * Responses and KISSKI; Anthropic and Gemini ignore it.
 */
export function threadCompletionRequest(options: {
  readonly route: ApiRouteConfiguration;
  readonly model: string;
  readonly threadId: string;
  readonly tools: readonly GtaToolDefinition[];
  readonly toolMode: GtaToolMode;
}): Omit<GtaCompletionRequest, "messages"> {
  const { route } = options;
  return {
    provider: apiKinds[route.api].gtaProvider,
    model: options.model,
    tools: options.tools.map((tool) => ({ ...tool, strict: false })),
    tool_mode: options.toolMode,
    prompt_cache_key: promptCacheKeyOf(options.threadId),
    ...(route.max_output_tokens !== undefined ? { max_output_tokens: route.max_output_tokens } : {}),
  };
}

/** Opaque, the same for every request of one Thread, derived from the Thread ID only. */
export function promptCacheKeyOf(threadId: string): string {
  return `dmw-${createHash("sha256").update(`dmw-thread:${threadId}`).digest("hex").slice(0, 32)}`;
}
