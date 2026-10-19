import { describe, expect, it } from "vitest";
import type { RouteOption } from "../../../api/threads/routeOptions";
import { routeFitOf, suggestedProfile } from "./routeChoices";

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

describe("the permission profile Go live… suggests (Q-81)", () => {
  const profiles = [
    { name: "dmw_tools_only", itemToolsWorkspace: "none" },
    { name: "annual-reports", itemToolsWorkspace: "read" },
  ] as const;

  it("keeps the Thread's own profile when no step reads a workspace file", () => {
    expect(suggestedProfile(profiles, "dmw_tools_only", [])).toBe("dmw_tools_only");
  });

  it("switches to a profile that opens the workspace to tools when a step needs it", () => {
    expect(suggestedProfile(profiles, "dmw_tools_only", ["choose_report"])).toBe("annual-reports");
  });

  it("keeps the Thread's own profile when it opens the workspace already, or when none does", () => {
    expect(suggestedProfile([...profiles, { name: "notes", itemToolsWorkspace: "read_write" }], "notes", ["choose_report"])).toBe("notes");
    expect(suggestedProfile([profiles[0]], "dmw_tools_only", ["choose_report"])).toBe("dmw_tools_only");
  });

  it("falls back to the first offered profile when the Thread's is not on this connector", () => {
    expect(suggestedProfile(profiles, "gone", [])).toBe("dmw_tools_only");
  });
});
