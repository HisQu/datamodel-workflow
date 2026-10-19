// What may not appear in the connector outside its GTA layer (ADR-0020,
// docs/adr/0020-llm-api-access-through-gta.md): GTA alone calls LLM provider APIs, so the
// connector has no provider SDK and speaks no provider's wire format. Read by
// scripts/check-provider-boundary.mjs, which `npm run check` runs.

/** Direct dependencies that would be a second provider layer. */
export const forbiddenPackages = [
  "openai",
  "@anthropic-ai/sdk",
  "@google/genai",
  "@google/generative-ai",
  "@google-cloud/vertexai",
  "@mistralai/mistralai",
  "cohere-ai",
  "groq-sdk",
  "ollama",
  "ai",
  "@aws-sdk/client-bedrock-runtime",
  "langchain",
];

/** Scopes whose every package is a provider SDK or a wrapper around them. */
export const forbiddenPackageScopes = ["@anthropic-ai/", "@ai-sdk/", "@langchain/", "@mistralai/"];

/** Agent adapters run over ACP; they are agents, not provider clients (ADR-0005). */
export const allowedPackages = ["@agentclientprotocol/*", "claude-agent-acp", "codex-acp"];

/** Provider API hosts. */
export const providerHosts = ["api.openai.com", "api.anthropic.com", "generativelanguage.googleapis.com", "chat-ai.academiccloud.de"];

/** Request fields of one provider's wire format. */
export const providerRequestFields = ["cache_control", "prompt_cache_key", "thought_signature", "generationConfig"];

/** Folders under `src/` where they may appear: the GTA layer and generated types. */
export const allowedSourceFolders = ["gta/", "**/generated/"];
