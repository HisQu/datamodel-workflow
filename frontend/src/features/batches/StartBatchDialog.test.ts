// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ListedConnector } from "../../api/connectorsApi";
import type { ThreadSettings } from "../../api/threads/liveMessages";
import type { RouteOption, RouteOptionListing } from "../../api/threads/routeOptions";
import i18n from "../../i18n";
import StartBatchDialog from "./StartBatchDialog";

/**
 * Sol's surface verdict on W-07, S16: a batch's LLM is chosen in the one LLM picker (F106, P-K),
 * with its stars, search and efforts; the batch keeps its own suggestion, an API-key route first.
 * Fictional PCs and LLMs only.
 */

vi.mock("../../api/connectorsApi", () => ({ listConnectors: vi.fn(() => Promise.resolve([PC])) }));
vi.mock("../../api/threads/routeOptions", () => ({ listRouteOptions: vi.fn(() => Promise.resolve(LISTING)) }));
vi.mock("../../api/threads/batchesApi", () => ({ controlBatch: vi.fn(), planBatch: vi.fn(), previewScope: vi.fn(), readBatch: vi.fn() }));
vi.mock("../../api/threads/threadsApi", () => ({ newClientKey: () => "fictional-key" }));
vi.mock("../profile/preferences/userPreferences", () => ({ useUserPreferences: () => ({ preferences: { starredLlms: [] } }), changePreferences: vi.fn() }));

const option = (route: RouteOption["route"]): RouteOption => ({ route, available: true, unavailableReason: null, routeIdentity: null, capabilities: [], fits: [], runsEveryTurn: true, dropsDefaultReplyTools: false });
const LISTING = vi.hoisted(() => ({}) as RouteOptionListing);
const PC = vi.hoisted(() => ({}) as ListedConnector);
Object.assign(LISTING, {
  reportReceivedAt: null,
  runningVersion: null,
  overridesUsed: [],
  workspaceFileSteps: [],
  suggestedPermissionProfile: "reviewed",
  needsRoute: true,
  options: [option({ kind: "agent", agent_id: "fictional-agent", model_id: null }), option({ kind: "api_key", route_id: "office-key", model_id: "fictional-api" })],
});
Object.assign(PC, {
  connectorId: "pc-b",
  state: "active",
  name: "Fictional PC B",
  device: { label: "Fictional PC B" },
  status: {
    online: true,
    agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [], reasoningEfforts: [] }],
    apiRoutes: [{ routeId: "office-key", status: "ready", baseUrlHost: "api.example.invalid", keyPresent: true, models: [{ modelId: "fictional-api", displayName: "Fictional API" }], unavailableBecause: null }],
    permissionProfiles: [],
  },
});

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

it("chooses the batch's LLM in the one LLM picker, its API-key suggestion chosen first", async () => {
  const source = { projectId: "p", threadId: "thread-1", title: "Fictional run", workflow: "w@1", contentVersion: "c@1", corpusVersion: "k@1", threadSettings: { route: null, permission_profile: "reviewed", fallback_routes: [] } as unknown as ThreadSettings, connectorId: "pc-b" };
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(StartBatchDialog, { source, onClose: () => undefined })));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });

  const listbox = document.querySelector('[role="listbox"]');
  expect(listbox).not.toBeNull();
  const chosen = [...(listbox?.querySelectorAll('[role="option"]') ?? [])].find((row) => row.querySelector('[aria-label="Chosen"]') !== null);
  expect(chosen?.textContent).toContain("Fictional API");
  expect(document.body.querySelector("select option[value^='api:']")).toBeNull();
});
