import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import { gtaProblemOf, keyAccepted } from "../routes/apiKey/apiFailures.js";
import type { ApiKeyResolver } from "../secrets/apiKeyResolver.js";
import type { ApiCapabilitySource } from "./apiRouteReports.js";

/** Runs `use` with a GTA that sees only `routes`, and stops it afterwards. */
export type WithGta = <T>(routes: { readonly configuration: ConnectorConfiguration; readonly apiKeys: ApiKeyResolver }, use: (gta: ApiCapabilitySource) => Promise<T>) => Promise<T>;

/** What the provider answered on one route that uses the key. */
export interface ApiKeyRouteCheck {
  readonly routeId: string;
  readonly accepted: boolean;
  /** The models it listed; empty when the listing failed. */
  readonly models: number;
  /** Why it was not accepted, or what it said beside accepting it (credit, rate); `null` when it listed. */
  readonly problem: { readonly code: string; readonly detail: string } | null;
}

export interface ApiKeyCheck {
  /** Each route that uses the key; empty when none does. */
  readonly routes: readonly ApiKeyRouteCheck[];
  /** Every route that uses the key accepts it; `true` when none does. */
  readonly accepted: boolean;
}

/**
 * Whether the provider accepts a key on every API route of this PC that uses it, before it is
 * stored (Q-93): GTA's model listing, forced past its cache, which costs nothing. Only the
 * provider's own answer counts: a listing that failed for another reason, such as a timeout,
 * proves nothing about the key, so the key is not accepted. (A route's usability with its
 * configured models is a different question, answered by the capability report.) The one check
 * for the `keys set` command and the PC's own page.
 */
export async function checkApiKey(configuration: ConnectorConfiguration, keyName: string, key: string, withGta: WithGta): Promise<ApiKeyCheck> {
  const routes = Object.fromEntries(Object.entries(configuration.api_routes).filter(([, route]) => route?.key === keyName));
  if (Object.keys(routes).length === 0) return { routes: [], accepted: true };
  const scoped = { ...configuration, api_routes: routes };
  const candidate: ApiKeyResolver = {
    resolveApiKey: (name) => Promise.resolve(name === keyName ? key : null),
    isApiKeyPresent: (name) => Promise.resolve(name === keyName),
  };
  const checks = await withGta({ configuration: scoped, apiKeys: candidate }, (gta) =>
    Promise.all(
      Object.keys(routes).map(async (routeId): Promise<ApiKeyRouteCheck> => {
        try {
          const listed = await gta.discover(routeId, true);
          return { routeId, accepted: true, models: listed.models.length, problem: null };
        } catch (error) {
          const problem = gtaProblemOf(error);
          return { routeId, accepted: keyAccepted(problem.code), models: 0, problem: { code: problem.code, detail: problem.detail } };
        }
      }),
    ),
  );
  return { routes: checks, accepted: checks.every((check) => check.accepted) };
}
