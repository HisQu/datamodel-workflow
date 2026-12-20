// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { WorkflowGraphDensity, WorkflowGraphLayout } from "../../../api/userPreferencesApi";
import { ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import WorkflowPage from "./WorkflowPage";

interface ShownView {
  readonly view: "read";
  readonly density: WorkflowGraphDensity;
  readonly layout: WorkflowGraphLayout;
}

const shown = vi.hoisted(() => ({
  views: [] as ShownView[],
  redirects: [] as { reference: string; carry: string | null }[],
  replaced: [] as string[],
}));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "fictional-project" }),
}));
// The account's default differs from the density the address chooses.
vi.mock("../../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../../api/userPreferencesApi");
  return {
    useUserPreferences: () => ({
      status: "loaded",
      saving: false,
      preferences: { ...DEFAULT_USER_PREFERENCES, workflowGraphDensity: "standard", workflowGraphLayout: "horizontal" },
    }),
    changePreferences: vi.fn(),
  };
});
/** The current lifecycle of the Workflow item, which the items feature reads. */
const stored = vi.hoisted((): { lifecycle: { state: string; replacedBy: string | null } | null } => ({
  lifecycle: null,
}));
vi.mock("../data/useProcess", () => ({
  useProcess: () => ({
    state: { status: "loaded", value: { workflow: { name: "Fictional Workflow", description: "" }, catalogue: {} } },
    reload: () => undefined,
  }),
}));
vi.mock("../../threads", () => ({ WorkflowRunsLink: () => null }));
vi.mock("../../items", () => ({
  ItemOrigin: ({ projectId, reference }: { projectId: string; reference: string }) =>
    createElement("p", { "data-origin-of": reference, "data-shown-in": projectId }),
  CurrentItemLifecycle: ({ reference }: { reference: string }) =>
    stored.lifecycle === null
      ? null
      : createElement("p", {
          "data-lifecycle": stored.lifecycle.state,
          "data-replacement": stored.lifecycle.replacedBy,
          "data-of": reference,
        }),
}));
vi.mock("../data/useWorkflowPlans", () => ({ useWorkflowPlans: () => new Map() }));
vi.mock("./WorkflowActions", () => ({ default: () => null }));
vi.mock("../../../shell/workspace", async (original) => ({
  ...(await original()),
  useTabTitle: () => undefined,
  usePaneRedirect: () => (route: string) => {
    shown.replaced.push(route);
  },
}));
vi.mock("../view/ProcessView", () => ({
  default: ({ density, layout }: { density: WorkflowGraphDensity; layout: WorkflowGraphLayout }) => {
    shown.views.push({ view: "read", density, layout });
    return null;
  },
}));
vi.mock("../../threads/prepare/author/EditAddressRedirect", () => ({
  default: ({ reference, carry = null }: { reference: string; carry?: string | null }) => {
    shown.redirects.push({ reference, carry });
    return null;
  },
}));

const REFERENCE = "01a15806-0000-7000-8000-000000000001@b02d5cd6a6548a048db75c2bf57e130ceaa6f9ff";
let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  shown.views = [];
  shown.redirects = [];
  shown.replaced = [];
  stored.lifecycle = null;
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  vi.unstubAllGlobals();
});

const lastShown = (): ShownView => {
  const view = shown.views.at(-1);
  if (view === undefined) throw new Error("The page showed no view");
  return view;
};

// Spec: decisions-frontend.md F76: the density belongs to the Workflow page's view; the preference is only the default.
describe("the Workflow page's density", () => {
  it("is the page's own, over the account's default", async () => {
    const router = createMemoryRouter([{ path: ROUTE_PATTERNS.workflow, element: createElement(WorkflowPage) }], {
      initialEntries: [`/workflows/${REFERENCE}?density=detailed`],
    });
    await act(async () => {
      root.render(withWorkspace(createElement(RouterProvider, { router }), router));
      await Promise.resolve();
    });
    expect(lastShown()).toMatchObject({ view: "read", density: "detailed" });
  });
});

// Spec: F59, as F76 (settled 29 Oct): the graph's direction belongs to the view; the preference is only the default.
describe("the Workflow page's direction", () => {
  it("is the page's own, over the account's default, which it shows until the page chooses", async () => {
    const router = createMemoryRouter([{ path: ROUTE_PATTERNS.workflow, element: createElement(WorkflowPage) }], {
      initialEntries: [`/workflows/${REFERENCE}?layout=vertical`, `/workflows/${REFERENCE}`],
      initialIndex: 0,
    });
    await act(async () => {
      root.render(withWorkspace(createElement(RouterProvider, { router }), router));
      await Promise.resolve();
    });
    expect(lastShown()).toMatchObject({ view: "read", layout: "vertical" });
    await act(async () => {
      await router.navigate(`/workflows/${REFERENCE}`);
      await Promise.resolve();
    });
    expect(lastShown()).toMatchObject({ view: "read", layout: "horizontal" });
  });
});

// Spec: ADR-0031 D2, CP-06: edit mode is the "Edit an item" step's view; its old address opens the edit's preparation.
it("opens edit mode's old address as the edit's preparation, with the item it carried", async () => {
  const router = createMemoryRouter([{ path: ROUTE_PATTERNS.workflow, element: createElement(WorkflowPage) }], {
    initialEntries: [`/workflows/${REFERENCE}?mode=edit&add=step-1@a`],
  });
  await act(async () => {
    root.render(withWorkspace(createElement(RouterProvider, { router }), router));
    await Promise.resolve();
  });
  expect(shown.redirects).toEqual([{ reference: REFERENCE, carry: "step-1@a" }]);
  expect(shown.views).toEqual([]);
});

// Spec: F131, WD-4: a Run's graph is its own page, never the Workflow graph with states; the old address opens it.
it("opens a Run's old address on the Workflow page as that Run's graph, without the Workflow graph", async () => {
  const router = createMemoryRouter([{ path: ROUTE_PATTERNS.workflow, element: createElement(WorkflowPage) }], {
    initialEntries: [`/workflows/${REFERENCE}?thread=fictional-run`],
  });
  await act(async () => {
    root.render(withWorkspace(createElement(RouterProvider, { router }), router));
    await Promise.resolve();
  });
  expect(shown.replaced).toEqual(["/threads/fictional-run/graph"]);
  expect(shown.views).toEqual([]);
});

// Spec: #251: the Workflow's own page has its star, and a retired Workflow says so and points to what replaces it, by the
// item's current lifecycle (Sol P2-4: an older version's address too).
it("stars the Workflow on its page and points a retired one to its replacement", async () => {
  stored.lifecycle = { state: "retired", replacedBy: "01a15806-0000-7000-8000-000000000009" };
  const router = createMemoryRouter([{ path: ROUTE_PATTERNS.workflow, element: createElement(WorkflowPage) }], {
    initialEntries: [`/workflows/${REFERENCE}`],
  });
  await act(async () => {
    root.render(withWorkspace(createElement(RouterProvider, { router }), router));
    await Promise.resolve();
  });
  expect(container.querySelector("button[aria-pressed]")?.getAttribute("aria-label")).toBe("workflows.list.star");
  expect(container.querySelector("[data-lifecycle]")?.getAttribute("data-lifecycle")).toBe("retired");
  expect(container.querySelector("[data-replacement]")?.getAttribute("data-replacement")).toBe(
    "01a15806-0000-7000-8000-000000000009",
  );
  expect(container.querySelector("[data-of]")?.getAttribute("data-of")).toBe(REFERENCE);
});

// Spec: Johannes, 1 Dec 08:41, F63: the Workflow's own page says where the version shown lives, as the project it is shown in sees it.
it("says on the Workflow's page where the version shown lives", async () => {
  const router = createMemoryRouter([{ path: ROUTE_PATTERNS.workflow, element: createElement(WorkflowPage) }], {
    initialEntries: [`/workflows/${REFERENCE}`],
  });
  await act(async () => {
    root.render(withWorkspace(createElement(RouterProvider, { router }), router));
    await Promise.resolve();
  });
  const origin = container.querySelector("header [data-origin-of]");
  expect(origin?.getAttribute("data-origin-of")).toBe(REFERENCE);
  expect(origin?.getAttribute("data-shown-in")).toBe("fictional-project");
});
