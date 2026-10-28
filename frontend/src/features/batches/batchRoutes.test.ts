import { describe, expect, it } from "vitest";
import type { RouteOption } from "../../api/threads/routeOptions";
import { batchRouteChoices, suggestedBatchRoute } from "./batchRoutes";

function option(route: RouteOption["route"], available = true, runsEveryTurn = true): RouteOption {
  return { route, available, unavailableReason: null, routeIdentity: null, capabilities: [], fits: [], runsEveryTurn, dropsDefaultReplyTools: false };
}

const codex = { kind: "agent", agent_id: "codex", model_id: null } as const;
const kisski = { kind: "api_key", route_id: "kisski", model_id: "fictional-model" } as const;

describe("batch routes", () => {
  it("suggests an API-key route before a subscription agent, and keeps the agent", () => {
    const choices = batchRouteChoices([option(codex), option(kisski)]);
    expect(choices.map((choice) => choice.route.kind)).toEqual(["api_key", "agent"]);
    expect(suggestedBatchRoute(choices, codex)).toBe(choices[0]?.key);
  });

  it("falls back to the vetted Thread's route and leaves out routes that cannot run every turn", () => {
    const choices = batchRouteChoices([option(codex), option(kisski, true, false), option({ ...kisski, route_id: "offline" }, false)]);
    expect(choices).toHaveLength(1);
    expect(suggestedBatchRoute(choices, codex)).toBe(choices[0]?.key);
    expect(suggestedBatchRoute([], codex)).toBeNull();
  });

  // Spec: Sol R3 S8: a route the default memory tools come off carries that answer into the batch's settings.
  it("carries the route options' answer on the default memory tools", () => {
    const [choice] = batchRouteChoices([{ ...option(kisski), dropsDefaultReplyTools: true }]);
    expect(choice?.dropsDefaultReplyTools).toBe(true);
  });
});
