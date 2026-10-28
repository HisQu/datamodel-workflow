import { describe, expect, it } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import type { RouteOptionListing } from "../../../api/threads/routeOptions";
import { draftWithDefault, draftWithStepRoute, firstDraft } from "./startRouteDraft";

const LISTING: RouteOptionListing = { reportReceivedAt: null, overridesUsed: [], options: [], workspaceFileSteps: [], suggestedPermissionProfile: "standard" };
const DEFAULT = { kind: "agent", agent_id: "codex", model_id: null } as const;
const OWN = { kind: "agent", agent_id: "codex", model_id: "fictional-small" } as const;

function pc(connectorId: string, agentStatus: string): ListedConnector {
  return { connectorId, state: "active", device: { label: connectorId }, status: { online: true, agents: [{ agentId: "codex", title: "Codex", status: agentStatus, models: [], reasoningEfforts: [] }], apiRoutes: [] } } as unknown as ListedConnector;
}

describe("the LLMs a start chooses (F106, TR-A2-04)", () => {
  it("starts on the first PC whose agent is usable, on the agent's default LLM", () => {
    expect(firstDraft([{ connector: pc("pc-a", "not_logged_in"), listing: LISTING }, { connector: pc("pc-b", "ready"), listing: LISTING }])).toEqual({ connectorId: "pc-b", route: DEFAULT, stepRoutes: {} });
    expect(firstDraft([])).toBeNull();
  });

  // Spec: a step runs where the Thread runs, so its own route belongs to the start's PC.
  it("keeps a step's own LLM when the default changes on the same PC, and drops it on another PC", () => {
    const draft = draftWithStepRoute({ connectorId: "pc-a", route: DEFAULT, stepRoutes: {} }, "tag", OWN);

    expect(draftWithDefault(draft, { connectorId: "pc-a", route: OWN }).stepRoutes).toEqual({ tag: OWN });
    expect(draftWithDefault(draft, { connectorId: "pc-b", route: DEFAULT }).stepRoutes).toEqual({});
    expect(draftWithStepRoute(draft, "tag", null).stepRoutes).toEqual({});
  });
});
