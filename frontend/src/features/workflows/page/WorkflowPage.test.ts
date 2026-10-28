// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { WorkflowGraphDensity } from "../../../api/userPreferencesApi";
import { ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import WorkflowPage from "./WorkflowPage";

interface ShownView { readonly view: "read" | "edit"; readonly density: WorkflowGraphDensity; readonly onClose?: () => void }

const shown = vi.hoisted(() => ({ views: [] as ShownView[] }));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "fictional-project" }) }));
// The account's default differs from the density the address chooses.
vi.mock("../../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../../api/userPreferencesApi");
  return { useUserPreferences: () => ({ preferences: { ...DEFAULT_USER_PREFERENCES, workflowGraphDensity: "standard" } }) };
});
vi.mock("../data/useProcess", () => ({
  useProcess: () => ({ state: { status: "loaded", value: { workflow: { name: "Fictional Workflow", description: "" }, catalogue: {} } }, reload: () => undefined }),
}));
vi.mock("./WorkflowActions", () => ({ default: () => null }));
// A Thread's live state reaches the page through the app shell's provider.
vi.mock("../../threads/live/threadLiveContext", () => ({ useLiveThread: () => undefined }));
vi.mock("../../../shell/workspace", () => ({ useTabTitle: () => undefined }));
vi.mock("../view/ProcessView", () => ({
  default: ({ density }: { density: WorkflowGraphDensity }) => { shown.views.push({ view: "read", density }); return null; },
}));
vi.mock("../edit/WorkflowEditMode", () => ({
  default: ({ density, onClose }: { density: WorkflowGraphDensity; onClose?: () => void }) => { shown.views.push({ view: "edit", density, onClose }); return null; },
}));

const REFERENCE = "01a15806-0000-7000-8000-000000000001@b02d5cd6a6548a048db75c2bf57e130ceaa6f9ff";
let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  shown.views = [];
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  vi.unstubAllGlobals();
});

const lastShown = (): ShownView => {
  const view = shown.views.at(-1);
  if (view === undefined) throw new Error("The page showed no view");
  return view;
};

// Spec: decisions-frontend.md F76: the density belongs to the Workflow page's view; the preference is only the default.
describe("the Workflow page's density", () => {
  it("stays the page's own from reading into edit mode and back", async () => {
    const router = createMemoryRouter([{ path: ROUTE_PATTERNS.workflow, element: createElement(WorkflowPage) }], {
      initialEntries: [`/workflows/${REFERENCE}?density=detailed`],
    });
    await act(async () => { root.render(createElement(RouterProvider, { router })); await Promise.resolve(); });
    expect(lastShown()).toMatchObject({ view: "read", density: "detailed" });

    await act(async () => { await router.navigate(`/workflows/${REFERENCE}?density=detailed&mode=edit`); });
    const editing = lastShown();
    expect(editing).toMatchObject({ view: "edit", density: "detailed" });

    await act(async () => { editing.onClose?.(); await Promise.resolve(); });
    expect(lastShown()).toMatchObject({ view: "read", density: "detailed" });
    expect(router.state.location.search).toBe("?density=detailed");
  });
});
