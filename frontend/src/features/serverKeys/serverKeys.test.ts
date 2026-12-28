import { describe, expect, it } from "vitest";
import i18n from "../../i18n";
import { budgetOf, decodeOverview, decodeProviderSpend } from "./serverKeysApi";

const OVERVIEW = {
  available: true,
  off_reason: null,
  keys: [
    {
      key_id: "k1",
      route_id: "fictional-route",
      api: "openai_compatible",
      base_url: "https://fictional.example.invalid/v1",
      models: ["fictional-model"],
      hint: "0000",
      state: "active",
      budget_calls: 100,
      budget_tokens: null,
      usage: { period: "2026-10", used_calls: 3, used_tokens: 120, reserved_calls: 4, unknown_calls: 1 },
      added_at: "2026-10-21T08:00:00Z",
      revoked_at: null,
    },
  ],
  hosts: [
    { user_id: "u1", user_name: "Ada Fictional", connector_id: "c1", online: false, paired_at: "2026-10-28T08:00:00Z" },
  ],
};

describe("server keys", () => {
  it("decodes the overview, which carries a key only as its hint, with its budget and DMW's count", () => {
    const overview = decodeOverview(OVERVIEW);
    expect(overview.keys[0]).toMatchObject({
      routeId: "fictional-route",
      hint: "0000",
      budgetCalls: 100,
      budgetTokens: null,
    });
    expect(overview.keys[0]?.usage).toEqual({
      period: "2026-10",
      usedCalls: 3,
      usedTokens: 120,
      reservedCalls: 4,
      unknownCalls: 1,
    });
    expect(overview.hosts).toEqual([
      { userId: "u1", userName: "Ada Fictional", online: false, pairedAt: "2026-10-28T08:00:00Z" },
    ]);
  });

  it("reads empty budget fields as no limit", () => {
    expect(budgetOf({ calls: "", tokens: " " })).toEqual({ budgetCalls: null, budgetTokens: null });
    expect(budgetOf({ calls: "20", tokens: "5000" })).toEqual({ budgetCalls: 20, budgetTokens: 5000 });
  });

  it("keeps a provider's spend that was not read apart from zero", () => {
    const spend = decodeProviderSpend({
      configured: ["openai", "anthropic"],
      providers: [
        {
          provider: "openai",
          scope: "organization",
          month: "2026-10",
          spent_usd: "2.00",
          spend_problem: null,
          limit_usd: "100",
          limit_source: "provider",
          limit_problem: null,
          read_at: "2026-10-28T09:30:00Z",
        },
        {
          provider: "anthropic",
          scope: "organization",
          month: "2026-10",
          spent_usd: null,
          spend_problem: "the admin key was refused (HTTP 403)",
          limit_usd: "50",
          limit_source: "stated",
          limit_problem: null,
          read_at: "2026-10-28T09:30:00Z",
        },
      ],
    });
    expect(spend.providers[0]).toMatchObject({ spentUsd: "2.00", limitSource: "provider" });
    expect(spend.providers[1]).toMatchObject({
      spentUsd: null,
      spendProblem: "the admin key was refused (HTTP 403)",
      limitSource: "stated",
    });
  });
});

// Spec (ADR-0023, GS-4): a person gets a DMW server through a group's permission; the page names it
// as the group's page does.
describe("the hint under DMW servers", () => {
  it.each(["en", "de"])("names the permission and the pages by their own words (%s)", (language) => {
    const t = i18n.getFixedT(language);
    const hint = t("serverKeys.hostsHint");
    for (const key of [
      "access.permissions.server_keys",
      "administration.title",
      "administration.pages.groups",
      "projects.menu.settings",
      "projects.settings.tabs.access",
    ])
      expect(hint).toContain(t(key));
    expect(hint).not.toContain("$t(");
  });
});
