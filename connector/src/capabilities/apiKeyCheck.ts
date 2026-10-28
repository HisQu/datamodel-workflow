import { ApiRouteReports, type ApiCapabilitySource } from "./apiRouteReports.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { ApiRouteReport } from "../protocol/messages.js";
import { keyAccepted } from "../routes/apiKey/apiFailures.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";

/** Runs `use` with a GTA that sees only `routes`, and stops it afterwards. */
export type WithGta = <T>(routes: { readonly configuration: ConnectorConfiguration; readonly apiKeys: ApiKeyResolver }, use: (gta: ApiCapabilitySource) => Promise<T>) => Promise<T>;

export interface ApiKeyCheck {
  /** Each route that uses the key, as the provider answered with it; empty when none does. */
  readonly reports: readonly ApiRouteReport[];
  /** Every route that uses the key accepts it; `true` when none does. */
  readonly accepted: boolean;
}

/**
 * Whether the provider accepts a key on every API route of this PC that uses it, before it is
 * stored (Q-93): GTA's model listing and route status, which cost nothing. The one check for the
 * `keys set` command and the PC's own page.
 */
export async function checkApiKey(configuration: ConnectorConfiguration, keyName: string, key: string, withGta: WithGta): Promise<ApiKeyCheck> {
  const routes = Object.fromEntries(Object.entries(configuration.api_routes).filter(([, route]) => route?.key === keyName));
  if (Object.keys(routes).length === 0) return { reports: [], accepted: true };
  const scoped = { ...configuration, api_routes: routes };
  const candidate: ApiKeyResolver = {
    resolveApiKey: (name) => Promise.resolve(name === keyName ? key : null),
    isApiKeyPresent: (name) => Promise.resolve(name === keyName),
  };
  const reports = await withGta({ configuration: scoped, apiKeys: candidate }, async (gta) => {
    const apiRoutes = new ApiRouteReports({ configuration: scoped, apiKeys: candidate, gta });
    await apiRoutes.discoverAll(true);
    return apiRoutes.reports("");
  });
  return { reports, accepted: reports.every((report) => report.problem === null || keyAccepted(report.problem.code)) };
}
