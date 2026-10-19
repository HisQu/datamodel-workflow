import type { InitializeResponse, SessionConfigOption } from "@agentclientprotocol/sdk";

import type { FoundFact } from "./capabilityFacts.js";

/**
 * What an ACP agent reports about itself, as facts (capabilities.md CAP-1, CAP-2). ACP
 * defines an omitted capability as unsupported, so a missing flag is a reported `false`,
 * not unknown (agentclientprotocol.com, "Initialization").
 */
export function initializeFacts(response: InitializeResponse): FoundFact[] {
  const capabilities = response.agentCapabilities;
  const prompt = capabilities?.promptCapabilities;
  const mcp = capabilities?.mcpCapabilities;
  const flag = (key: string, value: boolean | undefined | null, field: string): FoundFact => ({
    modelId: null,
    key,
    value: value === true,
    evidence: `acp initialize: ${field}`,
  });
  return [
    // Every ACP agent takes text prompts and stdio MCP servers, and DMW's tools reach it over MCP.
    { modelId: null, key: "text", value: true, evidence: "acp: every agent takes text prompts" },
    { modelId: null, key: "tools", value: true, evidence: "acp: every agent takes stdio MCP servers" },
    flag("image_input", prompt?.image, "promptCapabilities.image"),
    flag("audio_input", prompt?.audio, "promptCapabilities.audio"),
    flag("embedded_context", prompt?.embeddedContext, "promptCapabilities.embeddedContext"),
    flag("mcp_http", mcp?.http, "mcpCapabilities.http"),
    flag("session_load", capabilities?.loadSession, "agentCapabilities.loadSession"),
  ];
}

/**
 * What a session's config options say: a reasoning-effort choice (category `thought_level`)
 * for the model selected then. Categories are optional UX metadata, so their absence says
 * nothing (ACP "Session Config Options").
 */
export function sessionConfigFacts(options: readonly SessionConfigOption[]): FoundFact[] {
  const thoughtLevel = options.find((option) => option.category === "thought_level");
  if (thoughtLevel === undefined) return [];
  const model = options.find((option) => option.category === "model");
  const modelId = model !== undefined && typeof model.currentValue === "string" ? model.currentValue : null;
  return [{ modelId, key: "reasoning", value: true, evidence: "acp session: a thought_level config option" }];
}
