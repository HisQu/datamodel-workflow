import { describe, expect, it } from "vitest";
import type { ResolvedCapability, RouteOption } from "../../../api/threads/routeOptions";
import { contextSizeItem, contextTokensOfText, unknownContextSizeOf } from "./contextSizeOverride";

function option(capabilities: readonly ResolvedCapability[], extra: Partial<RouteOption> = {}): RouteOption {
  return {
    route: { kind: "api_key", route_id: "fictional", model_id: "fictional-open-70b" },
    available: true,
    unavailableReason: null,
    routeIdentity: "chat-ai.example.invalid",
    capabilities,
    fits: [],
    runsEveryTurn: true,
    dropsDefaultReplyTools: false,
    ...extra,
  };
}

const claim = (value: number) =>
  ({ value, source: "reported", observedAt: null, evidence: "listing", override: null }) as const;

describe("asking for a model's context size where it is picked (F39)", () => {
  it("asks only while no source decided it, and never takes an agent's estimate as the answer", () => {
    expect(unknownContextSizeOf(option([]))).toEqual({
      routeKind: "api_key",
      routeMatch: "chat-ai.example.invalid",
      modelMatch: "fictional-open-70b",
      hint: null,
    });
    const estimated: ResolvedCapability = {
      key: "context_tokens",
      description: null,
      decided: null,
      disagreeing: [],
      hint: claim(200000),
    };
    expect(unknownContextSizeOf(option([estimated]))?.hint).toBe(200000);
    expect(unknownContextSizeOf(option([{ ...estimated, decided: claim(128000), hint: null }]))).toBeNull();
    expect(unknownContextSizeOf(option([], { routeIdentity: null }))).toBeNull();
    expect(unknownContextSizeOf(undefined)).toBeNull();
  });

  it("takes only a positive whole number, and saves exactly that for this route and model", () => {
    expect(["", "0", "-5", "12.5", "32k", " "].map(contextTokensOfText)).toEqual([null, null, null, null, null, null]);
    expect(contextTokensOfText(" 32000 ")).toBe(32000);
    const subject = { routeKind: "agent", routeMatch: "fake-agent", modelMatch: "*", hint: null } as const;
    expect(contextSizeItem(subject, 32000, "the provider's model page", "Context size of fake-agent")).toEqual({
      kind: "capability_overrides",
      name: "Context size of fake-agent",
      description: "",
      entries: [
        {
          route_kind: "agent",
          route_match: "fake-agent",
          model_match: "*",
          key: "context_tokens",
          value: 32000,
          note: "the provider's model page",
        },
      ],
    });
  });
});
