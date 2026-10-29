// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { listRouteOptions, type RouteOptionListing } from "../../../api/threads/routeOptions";
import { changeSettings, type ThreadStepPlan } from "../../../api/threads/threadsApi";
import i18n from "../../../i18n";
import RunsWithCard, { ThreadDefaultRunsWith } from "./RunsWithCard";

/**
 * W-07 (DR-C-02): "Runs on" says where; "Runs with" says with what, in one component. The
 * Thread's default is said once, with Choose while nothing is chosen; a step only where it has
 * its own LLM, and its host may give it one. Fictional PCs and LLMs only.
 */

const thread = vi.hoisted(() => ({
  viewerIsHost: true,
  overview: {
    threadId: "thread-1",
    state: "live",
    attachedConnector: "pc-b",
    lastEntryNumber: 4,
    bindings: {},
    settings: { route: null, step_routes: {}, permission_profile: "reviewed-b", fallback_routes: [], reply_tools: { dmw: [], skill_servers: [], agent_skills: [] } },
  },
}));
vi.mock("../page/threadPageContext", () => ({ useThreadContext: () => ({ threadId: "thread-1", overview: thread.overview, viewerIsHost: thread.viewerIsHost }) }));
vi.mock("../../../api/connectorsApi", () => ({ listConnectors: vi.fn() }));
vi.mock("../../../api/threads/routeOptions", () => ({ listRouteOptions: vi.fn() }));
vi.mock("../../../api/threads/threadsApi", () => ({ changeSettings: vi.fn(() => Promise.resolve()) }));
vi.mock("../../connectors/setup/ConnectorSetupButton", () => ({ default: () => null }));
vi.mock("../../profile/preferences/userPreferences", () => ({ useUserPreferences: () => ({ preferences: { starredLlms: [] } }), changePreferences: vi.fn() }));

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const pcB = { connectorId: "pc-b", state: "active", name: "Fictional PC B", device: { label: "Fictional PC B" }, status: { online: true, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [{ modelId: "model-a", displayName: "Model A" }], reasoningEfforts: [] }], apiRoutes: [], permissionProfiles: [] } } as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue({ reportReceivedAt: null, overridesUsed: [], options: [], workspaceFileSteps: [], suggestedPermissionProfile: "reviewed-b", needsRoute: true } satisfies RouteOptionListing);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  vi.clearAllMocks();
});

async function render(element: ReturnType<typeof createElement>): Promise<void> {
  await act(async () => { root.render(element); await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); });
}

const button = (text: string) => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === text);

it("says the Thread's default once, with Choose while none is chosen, and writes the one chosen", async () => {
  await render(createElement(ThreadDefaultRunsWith));

  expect(container.textContent).toContain("No LLM chosen yet");
  await act(async () => { button("Choose")?.click(); await Promise.resolve(); });
  const modelA = [...container.querySelectorAll('[role="option"]')].find((option) => option.textContent.includes("Model A"));
  await act(async () => { modelA?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })); await Promise.resolve(); });

  expect(changeSettings).toHaveBeenCalledExactlyOnceWith("thread-1", 4, expect.objectContaining({ route: { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } }) as unknown, {});
});

const plan = (own: boolean) => ({ stepKey: "annotate", llmRequirements: { routeType: "https://w3id.org/hisqu/dmw/process#LlmRoute", requirements: [] }, runsWith: { route: { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" }, own } }) as unknown as ThreadStepPlan;

it("says nothing on a step that runs with the Thread's default; its host may give it its own", async () => {
  await render(createElement(RunsWithCard, { plan: plan(false) }));
  expect(container.textContent).not.toContain("Model A");
  expect(button("Own LLM for this step")).toBeDefined();

  thread.viewerIsHost = false;
  await render(createElement(RunsWithCard, { plan: plan(false) }));
  thread.viewerIsHost = true;
  expect(container.textContent).toBe("");
});

it("says a step's own LLM where it has one", async () => {
  await render(createElement(RunsWithCard, { plan: plan(true) }));

  expect(container.textContent).toContain("Model A");
  expect(button("Own LLM for this step")).toBeUndefined();
});
