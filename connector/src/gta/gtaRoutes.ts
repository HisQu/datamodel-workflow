import { createHash } from "node:crypto";

import type { ApiKind, ApiRouteConfiguration } from "../config/generated/connectorConfiguration.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import type { GtaRouteConfig } from "./gtaContract.js";

interface ApiKindFacts {
  /** GTA's provider ID. */
  readonly gtaProvider: GtaRouteConfig["provider"];
  /** The provider's API host, which the server's overrides match; `null`: the route's `base_url`. */
  readonly host: string | null;
  /** The API GTA calls, for people. */
  readonly api: string;
}

/** One API kind per provider; GTA picks the provider's newest native API (ADR-0020). */
export const apiKinds: Readonly<Record<ApiKind, ApiKindFacts>> = {
  openai: { gtaProvider: "openai", host: "api.openai.com", api: "OpenAI Responses" },
  anthropic: { gtaProvider: "anthropic", host: "api.anthropic.com", api: "Anthropic Messages" },
  gemini: { gtaProvider: "google", host: "generativelanguage.googleapis.com", api: "Gemini generateContent" },
  openai_compatible: { gtaProvider: "kisski", host: null, api: "OpenAI-compatible chat completions" },
};

/** The host a route calls: the provider's, or an OpenAI-compatible route's `base_url` host. */
export function routeHost(route: ApiRouteConfiguration): string {
  return apiKinds[route.api].host ?? new URL(route.base_url ?? "http://unknown.invalid").host;
}

/**
 * Names a key without revealing it, for GTA's capability cache: facts are found again when
 * the key changes. One-way and only the first 128 bits, so it is no stand-in for the key.
 */
export function keyFingerprint(apiKey: string): string {
  return `sha256:${createHash("sha256").update(`dmw-connector/gta-key\0${apiKey}`).digest("hex").slice(0, 32)}`;
}

/**
 * The configured API routes as GTA routes, each with its key from the keychain when it is
 * there (CN-9). The keys go to GTA's memory only; nothing here logs or stores them.
 */
export async function gtaRouteConfigs(configuration: ConnectorConfiguration, apiKeys: ApiKeyResolver): Promise<GtaRouteConfig[]> {
  const routes: GtaRouteConfig[] = [];
  for (const [routeId, route] of Object.entries(configuration.api_routes)) {
    if (route === undefined) continue;
    routes.push(gtaRouteConfig(routeId, route, await apiKeys.resolveApiKey(route.key)));
  }
  return routes;
}

export function gtaRouteConfig(routeId: string, route: ApiRouteConfiguration, apiKey: string | null): GtaRouteConfig {
  return {
    id: routeId,
    provider: apiKinds[route.api].gtaProvider,
    ...(route.base_url !== undefined ? { base_url: route.base_url } : {}),
    ...(apiKey !== null ? { credentials: { api_key: apiKey }, key_fingerprint: keyFingerprint(apiKey) } : {}),
  };
}
