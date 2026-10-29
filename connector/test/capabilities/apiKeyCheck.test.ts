import { describe, expect, it } from "vitest";

import type { ApiCapabilitySource } from "../../src/capabilities/apiRouteReports.js";
import { checkApiKey, type WithGta } from "../../src/capabilities/apiKeyCheck.js";
import type { GtaRouteCapabilities } from "../../src/gta/gtaContract.js";
import { JsonRpcError } from "../../src/gta/jsonRpcConnection.js";
import { testConfiguration } from "../support/fixtures.js";

const listed: GtaRouteCapabilities = {
  route: { id: "local", provider: "kisski" },
  listing_digest: "0".repeat(64),
  discovered_at: "2026-10-29T08:00:00+00:00",
  listed_at: "2026-10-29T08:00:00+00:00",
  models: [{ model: "fake-model", display_name: "Fake model" }],
};

/** A GTA whose listing answers `outcome`, recording what it was asked. */
function gtaAnswering(outcome: GtaRouteCapabilities | Error): { withGta: WithGta; asked: string[] } {
  const asked: string[] = [];
  const gta: ApiCapabilitySource = {
    discover: (routeId, force) => {
      asked.push(`${routeId} force=${String(force)}`);
      return outcome instanceof Error ? Promise.reject(outcome) : Promise.resolve(outcome);
    },
    routesStatus: () => Promise.resolve([]),
  };
  return { withGta: (_routes, use) => use(gta), asked };
}

describe("checking a key before it is stored (Q-93, W-06)", () => {
  // The test route lists configured models, so it would be usable without a listing: that must not count.
  const configuration = testConfiguration();

  it("accepts a key the provider lists models with, asking past GTA's cache", async () => {
    const { withGta, asked } = gtaAnswering(listed);
    const check = await checkApiKey(configuration, "fictional-key", "sk-fictional", withGta);
    expect(check.accepted).toBe(true);
    expect(asked).toEqual(["local force=true"]);
  });

  it("never takes a failed listing for acceptance: a timeout says nothing about the key", async () => {
    const { withGta } = gtaAnswering(new Error("socket hang up"));
    expect((await checkApiKey(configuration, "fictional-key", "sk-fictional", withGta)).accepted).toBe(false);
  });

  it("refuses a key the provider refuses, and accepts one whose account is only out of credit", async () => {
    const refused = gtaAnswering(new JsonRpcError(-32001, "refused", { gta_code: "authentication" }));
    expect((await checkApiKey(configuration, "fictional-key", "sk-fictional", refused.withGta)).routes[0]).toMatchObject({ accepted: false, problem: { code: "provider_authentication_failed" } });
    const broke = gtaAnswering(new JsonRpcError(-32001, "no credit", { gta_code: "insufficient_credits" }));
    expect((await checkApiKey(configuration, "fictional-key", "sk-fictional", broke.withGta)).accepted).toBe(true);
  });
});
