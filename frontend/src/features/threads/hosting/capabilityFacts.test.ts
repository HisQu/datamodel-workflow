import { describe, expect, it } from "vitest";
import type { RouteOption } from "../../../api/threads/routeOptions";
import { assertableGaps } from "./capabilityFacts";

const OPTION: RouteOption = {
  route: { kind: "api_key", route_id: "kisski", model_id: "fictional-open-70b" },
  available: true,
  unavailableReason: null,
  routeIdentity: "chat-ai.example.invalid",
  capabilities: [],
  fits: [
    {
      stepKey: null,
      requirements: [
        {
          capability: "text",
          equals: true,
          atLeast: null,
          outcome: "unknown",
          matchedKey: null,
          source: null,
          evidence: null,
          hint: null,
        },
      ],
      gaps: [{ capability: "text", known: "unknown" }],
    },
    {
      stepKey: "annotate",
      requirements: [
        {
          capability: "text",
          equals: true,
          atLeast: null,
          outcome: "unknown",
          matchedKey: null,
          source: null,
          evidence: null,
          hint: null,
        },
        {
          capability: "context_tokens",
          equals: null,
          atLeast: 32000,
          outcome: "unknown",
          matchedKey: null,
          source: null,
          evidence: null,
          hint: null,
        },
        {
          capability: "reasoning",
          equals: true,
          atLeast: null,
          outcome: "not_met",
          matchedKey: "reasoning",
          source: "reported",
          evidence: "fictional",
          hint: null,
        },
      ],
      gaps: [],
    },
  ],
  runsEveryTurn: false,
  dropsDefaultReplyTools: false,
};

describe("capabilities a team could assert for a route (CAP-4)", () => {
  it("offers each unknown requirement once, with the value it asks for, and never a known lack", () => {
    expect(assertableGaps(OPTION)).toEqual([
      {
        routeKind: "api_key",
        routeMatch: "chat-ai.example.invalid",
        modelMatch: "fictional-open-70b",
        key: "text",
        value: true,
      },
      {
        routeKind: "api_key",
        routeMatch: "chat-ai.example.invalid",
        modelMatch: "fictional-open-70b",
        key: "context_tokens",
        value: 32000,
      },
    ]);
    // matches an agent's default model with *.
    {
      const agent: RouteOption = {
        ...OPTION,
        route: { kind: "agent", agent_id: "claude-code", model_id: null },
        routeIdentity: "claude-agent-acp",
      };
      expect(assertableGaps(agent)[0]).toMatchObject({
        routeKind: "agent",
        routeMatch: "claude-agent-acp",
        modelMatch: "*",
      });
    }
  });
});
