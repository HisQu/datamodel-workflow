import { describe, expect, it } from "vitest";
import { grantActions, termsOf } from "./grantRules";
import { decodeOverview } from "./serverKeysApi";

const OVERVIEW = {
  available: true,
  off_reason: null,
  keys: [
    {
      key_id: "k1",
      route_id: "fictional-route",
      api: "openai_compatible",
      base_url: "https://fictional.example.invalid/v1",
      trial_allowed: false,
      host_pays_allowed: true,
      models: ["fictional-model"],
      hint: "0000",
      state: "active",
      added_at: "2026-10-21T08:00:00Z",
      revoked_at: null,
    },
  ],
  grants: [
    {
      grant_id: "g1",
      user_id: "u1",
      user_name: "Ada Fictional",
      kind: "trial",
      state: "suspended",
      routes: null,
      budget_calls: 100,
      budget_tokens: null,
      expires_at: "2026-11-04T08:00:00Z",
      usage: { period: "total", used_calls: 3, used_tokens: 120, reserved_calls: 0 },
      connector_id: "c1",
      online: false,
      issued_at: "2026-10-21T08:00:00Z",
    },
    {
      grant_id: "g2",
      user_id: null,
      user_name: null,
      kind: "pool",
      state: "active",
      routes: null,
      budget_calls: null,
      budget_tokens: 1000000,
      expires_at: null,
      usage: { period: "2026-10", used_calls: 0, used_tokens: 0, reserved_calls: 0 },
      connector_id: null,
      online: false,
      issued_at: "2026-10-21T08:00:00Z",
    },
  ],
};

describe("server keys", () => {
  it("decodes the overview, which carries a key only as its hint", () => {
    const overview = decodeOverview(OVERVIEW);
    expect(overview.keys[0]).toMatchObject({ routeId: "fictional-route", hint: "0000", trialAllowed: false, hostPaysAllowed: true });
    expect(overview.grants[1]).toMatchObject({ kind: "pool", userId: null, budgetTokens: 1000000 });
    expect(overview.grants[0]).toMatchObject({ kind: "trial", state: "suspended", routes: null, budgetCalls: 100, budgetTokens: null });
    expect(overview.grants[0]?.usage).toEqual({ period: "total", usedCalls: 3, usedTokens: 120 });
  });

  it("offers the actions the grant's state allows", () => {
    expect(grantActions({ state: "active" })).toEqual(["suspend", "revoke"]);
    expect(grantActions({ state: "suspended" })).toEqual(["resume", "revoke"]);
    expect(grantActions({ state: "revoked" })).toEqual([]);
  });

  it("reads empty fields as no limit and every route", () => {
    expect(termsOf({ calls: "", tokens: " ", expires: "", chosen: null })).toEqual({ routes: null, budgetCalls: null, budgetTokens: null, expiresAt: null });
    expect(termsOf({ calls: "20", tokens: "5000", expires: "2026-11-04", chosen: ["fictional-route"] })).toEqual({
      routes: ["fictional-route"],
      budgetCalls: 20,
      budgetTokens: 5000,
      expiresAt: "2026-11-04T23:59:59.000Z",
    });
  });
});
