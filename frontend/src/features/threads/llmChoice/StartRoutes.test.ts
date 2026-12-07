// @vitest-environment happy-dom
import { act, createElement, useCallback, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { listStartRouteOptions, type RouteOption } from "../../../api/threads/routeOptions";
import { readStartAutomaticHost } from "../../../api/threads/threadHostingApi";
import i18n from "../../../i18n";
import { suggestedBatchDraft } from "../prepare/run/batch/batchRoutes";
import { StartRoutes } from "./StartRoutes";
import type { StartRouteDraft } from "./startRouteDraft";
import { StartRoutesContext } from "./startRoutesContext";

vi.mock("../../../api/connectorsApi", () => ({ listConnectors: vi.fn() }));
vi.mock("../../../api/threads/routeOptions", () => ({ listStartRouteOptions: vi.fn() }));
vi.mock("../../../api/threads/threadHostingApi", () => ({ readStartAutomaticHost: vi.fn() }));

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => { root.unmount(); });
  container.remove();
});

const agent = { kind: "agent", agent_id: "fictional-agent", model_id: null } as const;
const apiKey = { kind: "api_key", route_id: "fictional-key", model_id: "fictional-llm" } as const;

function pc(connectorId: string, profiles: readonly string[]): ListedConnector {
  return { connectorId, name: `PC ${connectorId}`, state: "active", status: { online: true, agents: [], apiRoutes: [], permissionProfiles: profiles.map((name) => ({ name })) } } as unknown as ListedConnector;
}

function offered(route: RouteOption["route"]): RouteOption {
  return { route, available: true, unavailableReason: null, routeIdentity: null, capabilities: [], fits: [], runsEveryTurn: true, dropsDefaultReplyTools: false };
}

// Spec: UC-8 with the batch admission of `planning.py`: a batch that keeps the vetted Run's permissions runs only on a
// PC that offers them, and the chosen PC stays named while the picker asks again with the chosen route (Sol r2).
it("offers a batch keeping a vetted Run's permissions only the PCs with them, and names the chosen PC while it asks again", async () => {
  vi.mocked(listConnectors).mockResolvedValue([pc("pc-1", ["dmw_tools_only"]), pc("pc-2", ["dmw_tools_only", "vetted"])]);
  let asksAgain = false;
  vi.mocked(listStartRouteOptions).mockImplementation((question, connectorId) => {
    asksAgain ||= question.routes !== null;
    const listing = { reportReceivedAt: null, overridesUsed: [], options: [offered(connectorId === "pc-1" ? apiKey : agent)], workspaceFileSteps: [], suggestedPermissionProfile: "dmw_tools_only", needsRoute: true };
    // Once a route is chosen, the next answer is slow: it never comes here.
    return question.routes === null ? Promise.resolve(listing) : new Promise(() => undefined);
  });
  vi.mocked(readStartAutomaticHost).mockResolvedValue({ connectorId: "pc-1", route: agent, settings: null, lastEntryNumber: null });
  const drafts: (StartRouteDraft | null)[] = [];
  function Preparation() {
    const [draft, setDraft] = useState<StartRouteDraft | null | undefined>(undefined);
    const onDraftChange = useCallback((changed: StartRouteDraft | null) => { drafts.push(changed); setDraft(changed); }, []);
    const firstDraft = useCallback((choices: Parameters<typeof suggestedBatchDraft>[0], automatic: StartRouteDraft | null) => suggestedBatchDraft(choices, agent, automatic), []);
    const value = { projectId: "fictional-project", workflow: "annotate@1", contentVersion: "content@c1", draft, onDraftChange, disabled: false, profile: "vetted", firstDraft };
    return createElement(StartRoutesContext.Provider, { value }, createElement(StartRoutes));
  }
  await act(async () => { root.render(createElement(Preparation)); await new Promise((resolve) => setTimeout(resolve, 0)); });
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
  // pc-1's API key would come first, but pc-1 lacks the permissions: the vetted Run's own LLM on pc-2.
  expect(drafts).toEqual([{ connectorId: "pc-2", route: agent, stepRoutes: {} }]);
  expect(asksAgain).toBe(true);
  expect(container.textContent).toContain("on PC pc-2");
});
