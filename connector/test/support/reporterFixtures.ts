import type { ApiCapabilitySource } from "../../src/capabilities/apiRouteReports.js";
import { CapabilityReporter, type CapabilityReporterDependencies } from "../../src/capabilities/capabilityReporter.js";
import { FactStore } from "../../src/capabilities/facts/factStore.js";
import type { GtaRouteCapabilities } from "../../src/gta/gtaContract.js";
import { JsonRpcError } from "../../src/gta/jsonRpcConnection.js";
import { LocalFirstApiKeyResolver } from "../../src/secrets/apiKeyResolver.js";
import { temporaryDirectory, testConfiguration, useFakeAgent } from "./fixtures.js";
import { InMemorySecretStore } from "./inMemorySecretStore.js";

/** A capability reporter over the scripted fake agent and a fake GTA (the reporter's own tests and its report's pins). */
export function fakeGta(discovery: GtaRouteCapabilities | JsonRpcError): ApiCapabilitySource & { identity: null } {
  return {
    discover: () => (discovery instanceof JsonRpcError ? Promise.reject(discovery) : Promise.resolve(discovery)),
    routesStatus: () => Promise.resolve([{ route_id: "local", state: "insufficient_credits", retry_after_seconds: 60, observed_at: "2026-10-20T09:00:00+00:00" }]),
    identity: null,
  };
}

export function reporterFor(extraToml: string, discovery: GtaRouteCapabilities | JsonRpcError, keys: Record<string, string>, agentToml = "", accountChangeFailed?: CapabilityReporterDependencies["accountChangeFailed"]) {
  useFakeAgent("normal");
  const dataDirectory = temporaryDirectory("reporter");
  const store = new InMemorySecretStore();
  for (const [name, value] of Object.entries(keys)) store.write(name, value);
  const factStore = new FactStore(dataDirectory);
  const reporter = new CapabilityReporter({
    configuration: testConfiguration(extraToml, agentToml),
    connectorVersion: "0.0.0-test",
    probeOptions: { dataDirectory, connectorVersion: "0.0.0-test", initializeTimeoutMilliseconds: 10_000 },
    apiKeys: new LocalFirstApiKeyResolver(store),
    factStore,
    gta: fakeGta(discovery),
    ...(accountChangeFailed === undefined ? {} : { accountChangeFailed }),
  });
  return { reporter, factStore, dataDirectory };
}

export const listed: GtaRouteCapabilities = {
  route: { id: "local", provider: "kisski" },
  listing_digest: "0".repeat(64),
  discovered_at: "2026-10-20T08:00:00+00:00",
  listed_at: "2026-10-20T08:00:00+00:00",
  models: [
    { model: "fake-model", display_name: "Fake model", context_window_tokens: { value: 100_000, source: "reported" }, native_tool_calls: { value: true, source: "probed" } },
    { model: "other-model", display_name: "Other", context_window_tokens: { value: 5_000, source: "reported" } },
  ],
};
