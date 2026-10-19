import { describe, expect, it } from "vitest";
import type { RouteOption } from "../../../api/threads/routeOptions";
import { routeFitOf } from "./routeChoices";

const KNOWN: RouteOption = {
  route: { kind: "agent", agent_id: "fake", model_id: "fake-model-a" },
  available: true,
  unavailableReason: null,
  routeIdentity: "fake-agent",
  capabilities: [],
  fits: [
    { stepKey: null, requirements: [], gaps: [] },
    { stepKey: "annotate", requirements: [], gaps: [] },
  ],
  runsEveryTurn: true,
};

const UNLISTED: RouteOption = {
  route: { kind: "agent", agent_id: "unlisted", model_id: null },
  available: true,
  unavailableReason: null,
  routeIdentity: "unlisted-agent",
  capabilities: [],
  fits: [
    { stepKey: null, requirements: [], gaps: [{ capability: "text", known: "unknown" }] },
    {
      stepKey: "annotate",
      requirements: [],
      gaps: [
        { capability: "tools", known: "unknown" },
        { capability: "reasoning", known: "no" },
      ],
    },
  ],
  runsEveryTurn: false,
};

describe("how a route fits the Thread's turns (Q-63)", () => {
  it("is unchecked until the server answered, or for a route it did not list", () => {
    expect(routeFitOf(null, KNOWN.route)).toEqual({ kind: "unchecked" });
    expect(routeFitOf([KNOWN], { kind: "api_key", route_id: "elsewhere", model_id: "m" })).toEqual({ kind: "unchecked" });
    expect(routeFitOf([KNOWN], null)).toEqual({ kind: "unchecked" });
  });

  it("fits when the server found every turn's capabilities", () => {
    expect(routeFitOf([KNOWN, UNLISTED], { kind: "agent", agent_id: "fake", model_id: "fake-model-a" })).toEqual({ kind: "fits" });
  });

  it("names each turn's gaps, and keeps unknown apart from lacking", () => {
    expect(routeFitOf([KNOWN, UNLISTED], { kind: "agent", agent_id: "unlisted", model_id: null })).toEqual({
      kind: "lacks",
      gaps: [
        { stepKey: null, capability: "text", known: "unknown" },
        { stepKey: "annotate", capability: "tools", known: "unknown" },
        { stepKey: "annotate", capability: "reasoning", known: "no" },
      ],
    });
  });
});
