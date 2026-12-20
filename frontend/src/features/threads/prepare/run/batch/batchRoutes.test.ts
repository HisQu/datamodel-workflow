import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../../../api/connectorsApi";
import type { RouteOption } from "../../../../../api/threads/routeOptions";
import type { ConnectorOptions } from "../../../llmChoice/llmOptions";
import { suggestedBatchDraft } from "./batchRoutes";

function option(route: RouteOption["route"], available = true, runsEveryTurn = true): RouteOption {
  return {
    route,
    available,
    unavailableReason: null,
    routeIdentity: null,
    capabilities: [],
    fits: [],
    runsEveryTurn,
    dropsDefaultReplyTools: false,
  };
}

function pc(connectorId: string, options: readonly RouteOption[]): ConnectorOptions {
  const listing = {
    reportReceivedAt: null,
    overridesUsed: [],
    options,
    workspaceFileSteps: [],
    suggestedPermissionProfile: "dmw_tools_only",
    needsRoute: true,
  };
  return { connector: { connectorId } as ListedConnector, listing };
}

const codex = { kind: "agent", agent_id: "codex", model_id: null } as const;
const kisski = { kind: "api_key", route_id: "kisski", model_id: "fictional-model" } as const;
const automatic = { connectorId: "pc-auto", route: codex, stepRoutes: {} };

// Spec: workflows.md, batch runs: the batch's route is suggested API key first (audit §9.1), then the vetted Run's own.
describe("a batch's first LLM", () => {
  it("is an API-key route that runs every turn, on whichever PC offers it", () => {
    expect(suggestedBatchDraft([pc("pc-1", [option(codex)]), pc("pc-2", [option(kisski)])], codex, automatic)).toEqual({
      connectorId: "pc-2",
      route: kisski,
      stepRoutes: {},
    });
  });

  it("is the vetted Run's own when no API-key route can run every turn", () => {
    const choices = [
      pc("pc-1", [option(kisski, true, false), option({ ...kisski, route_id: "offline" }, false), option(codex)]),
    ];
    expect(suggestedBatchDraft(choices, { ...codex, reasoning_effort: "high" }, automatic)).toEqual({
      connectorId: "pc-1",
      route: codex,
      stepRoutes: {},
    });
    // is automatic hosting's choice otherwise.
    expect(suggestedBatchDraft([], codex, automatic)).toBe(automatic);
    expect(suggestedBatchDraft([pc("pc-1", [option(codex)])], null, null)).toBeNull();
  });
});
