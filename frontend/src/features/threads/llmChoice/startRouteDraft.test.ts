import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import type { RouteOptionListing } from "../../../api/threads/routeOptions";
import type { StepPlan } from "../../../api/content/stepPlans";
import { draftWithDefault, draftWithStepRoute, firstDraft, needsRoutes } from "./startRouteDraft";

const LISTING: RouteOptionListing = { reportReceivedAt: null, overridesUsed: [], options: [], workspaceFileSteps: [], suggestedPermissionProfile: "standard" };
const DEFAULT = { kind: "agent", agent_id: "codex", model_id: null } as const;
const OWN = { kind: "agent", agent_id: "codex", model_id: "fictional-small" } as const;

function pc(connectorId: string, agentStatus: string, apiModels: readonly string[] = []): ListedConnector {
  const apiRoutes = apiModels.length === 0 ? [] : [{ routeId: "office-key", status: "ready", baseUrlHost: "api.example.invalid", keyPresent: true, blocksTurns: false, models: apiModels.map((modelId) => ({ modelId, displayName: modelId })) }];
  return { connectorId, state: "active", device: { label: connectorId }, status: { online: true, agents: [{ agentId: "codex", title: "Codex", status: agentStatus, models: [], reasoningEfforts: [] }], apiRoutes } } as unknown as ListedConnector;
}

describe("the LLMs a start chooses (F106, TR-A2-04)", () => {
  it("starts on the first PC whose agent is usable, on the agent's default LLM", () => {
    expect(firstDraft([{ connector: pc("pc-a", "not_logged_in"), listing: LISTING }, { connector: pc("pc-b", "ready"), listing: LISTING }])).toEqual({ connectorId: "pc-b", route: DEFAULT, stepRoutes: {} });
    expect(firstDraft([])).toBeNull();
    // Sol S1: only API keys usable: the first one's first LLM, so no unchosen route runs the first agent step.
    expect(firstDraft([{ connector: pc("pc-c", "not_logged_in", ["fictional-api"]), listing: LISTING }])).toEqual({ connectorId: "pc-c", route: { kind: "api_key", route_id: "office-key", model_id: "fictional-api" }, stepRoutes: {} });
  });

  it("chooses LLMs only for a Workflow with an agent step", () => {
    const step = (runsWith: boolean) => ({ stepKey: "s", runsWith: runsWith ? { routeType: "LlmRoute", requirements: [] } : null }) as unknown as StepPlan;

    expect(needsRoutes([step(false), step(true)])).toBe(true);
    expect(needsRoutes([step(false)])).toBe(false);
  });

  // Spec: Sol S3: nothing the person chose is dropped unasked; the step's row says when the PC doesn't offer it.
  it("keeps a step's own LLM when the default changes, on any PC, until the person takes it off", () => {
    const draft = draftWithStepRoute({ connectorId: "pc-a", route: DEFAULT, stepRoutes: {} }, "tag", OWN);

    expect(draftWithDefault(draft, { connectorId: "pc-a", route: OWN }).stepRoutes).toEqual({ tag: OWN });
    expect(draftWithDefault(draft, { connectorId: "pc-b", route: DEFAULT }).stepRoutes).toEqual({ tag: OWN });
    expect(draftWithStepRoute(draft, "tag", null).stepRoutes).toEqual({});
  });
});
