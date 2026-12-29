// @vitest-environment happy-dom
import { Layout, TabSetNode, type TabNode } from "flexlayout-react";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { freshLayout, runOfTab, showBeside, tabOnPlace, tabsOf, type TabLayoutModel } from "./tabLayout";
import { createMemoryRouter } from "react-router";
import { WorkspaceController } from "../workspaceController";
import TabLayoutView from "./TabLayoutView";
import i18n from "../../../i18n";
import fs from "node:fs";
import path from "node:path";

vi.mock("./TabHost", () => ({ default: () => null }));
// No Run runs here; the marks have their own test (runTabMarks.test.ts).
vi.mock("../../../features/threads", () => ({ RunTabMark: () => null, useRunTabMarks: () => new Map() }));
// The window's projects, still loading unless a test lists them: tabs carry no project's name.
const projectList = vi.hoisted(
  (): {
    value: { projects: unknown; believed: () => null; mayChoose: (project: { installationOwned: boolean }) => boolean };
  } => ({
    value: { projects: { status: "loading" }, believed: () => null, mayChoose: () => true },
  }),
);
vi.mock("../../../projects/projectContext", async (original) => ({
  ...(await original()),
  useProjectList: () => projectList.value,
}));

let host: HTMLDivElement;
let root: Root;

async function render(model: TabLayoutModel) {
  await act(async () => {
    root.render(createElement(Layout, { model, factory: (node: TabNode) => createElement("p", null, node.getName()) }));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  projectList.value = { projects: { status: "loading" }, believed: () => null, mayChoose: () => true };
  vi.unstubAllGlobals();
  localStorage.clear();
});

// Spec: a Run's tab carries its status mark (`useRunTabMarks`), also where its address names an offer about it.
it("knows the Run whose page a tab shows, by either address of it, and none for another page", () => {
  const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
  const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "runs-of-tabs");
  const first = controller.getSnapshot().activeTab;
  for (const route of ["/threads/run-1", "/threads/run-2/host-offers/offer-1", "/data-model/instances/run-3/4"])
    controller.open(first, route, "newTab");
  expect(tabsOf(controller.model).map(runOfTab)).toEqual([null, "run-1", "run-2", null]);
  router.dispose();
});

describe("the tab layout (F90)", () => {
  // Spec: Johannes, 6 Nov correction: each pane closes only its own tabs. The other pane's
  // tabs and selection survive and the split collapses; the originating toolbar owns scope.
  it.each([
    [0, "en", "Close tabs in this pane"],
    [1, "de", "Tabs in diesem Bereich schließen"],
  ] as const)("closes pane %s without changing the other pane", async (side, locale, label) => {
    await i18n.changeLanguage(locale);
    const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
    const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "close-pane");
    const detach = controller.attach();
    const first = controller.getSnapshot().activeTab;
    controller.open(first, "/workflows", "newTab");
    controller.open(first, "/items/example@v1", "beside");
    const right = controller.listTabs().find(({ name }) => name === "/items/example@v1")?.id;
    if (right === undefined) throw new Error("missing right-pane tab");
    controller.open(right, "/threads/running", "newTab");
    const groups = [...new Set(tabsOf(controller.model).map((tab) => tab.getParent()))];
    const other = groups[1 - side];
    if (!(other instanceof TabSetNode)) throw new Error("missing other pane");
    const keptIds = other.getChildren().map((tab) => tab.getId());
    const keptSelection = other.getSelectedNode()?.getId();
    const closedRoutes = side === 0 ? ["/workflows", "/documents"] : ["/threads/running", "/items/example@v1"];
    await act(async () => {
      root.render(createElement(TabLayoutView, { controller, tabRoutes: { inProject: [], outside: [] } }));
      await Promise.resolve();
    });
    // This toolbar position also invokes the superseded global implementation at the proof parent.
    const closePane = host.querySelectorAll<HTMLButtonElement>(".app-tab-strip-buttons > button:last-child")[side];
    await act(async () => {
      closePane?.click();
      await Promise.resolve();
    });
    expect(controller.listTabs().map(({ id }) => id)).toEqual(keptIds);
    expect(other.getSelectedNode()?.getId()).toBe(keptSelection);
    const remainingGroups: string[] = [];
    controller.model.visitNodes((node) => {
      if (node.getType() === "tabset") remainingGroups.push(node.getId());
    });
    expect(remainingGroups).toEqual([other.getId()]);
    expect(controller.getSnapshot().recentlyClosed.map(({ route }) => route)).toEqual(closedRoutes);
    expect(closePane?.getAttribute("aria-label")).toBe(label);
    expect(closePane?.title).toBe(label);
    detach();
  });

  // Spec: each pane's draft guards run in order; Keep stops that pane and leaves the other alive.
  it("stops at a kept draft in its originating pane, then closes only that pane when allowed", async () => {
    await i18n.changeLanguage("en");
    const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
    const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "pane-draft");
    const detach = controller.attach();
    const first = controller.getSnapshot().activeTab;
    controller.open(first, "/workflows", "newTab");
    controller.open(first, "/items/example@v1", "newTab");
    controller.open(first, "/threads/running", "beside");
    const second = controller.listTabs()[1]?.id ?? "";
    let acceptFirst: (() => void) | undefined;
    controller.guardTab(first, (close) => {
      acceptFirst = close;
    });
    controller.guardTab(second, () => undefined);
    await act(async () => {
      root.render(createElement(TabLayoutView, { controller, tabRoutes: { inProject: [], outside: [] } }));
      await Promise.resolve();
    });
    const closePane = () => host.querySelector<HTMLButtonElement>(".app-tab-strip-buttons > button:last-child");
    act(() => {
      closePane()?.click();
    });
    expect(controller.getSnapshot().openRoutes).toEqual([
      "/documents",
      "/workflows",
      "/items/example@v1",
      "/threads/running",
    ]);
    act(() => {
      acceptFirst?.();
    });
    expect(controller.getSnapshot().openRoutes).toEqual(["/workflows", "/items/example@v1", "/threads/running"]);
    expect(controller.getSnapshot().recentlyClosed.map(({ route }) => route)).toEqual(["/documents"]);
    controller.guardTab(second, (close) => {
      close();
    });
    await act(async () => {
      closePane()?.click();
      await Promise.resolve();
    });
    expect(controller.getSnapshot().openRoutes).toEqual(["/threads/running"]);
    expect(controller.getSnapshot().recentlyClosed.map(({ route }) => route)).toEqual([
      "/items/example@v1",
      "/workflows",
      "/documents",
    ]);
    detach();
  });

  // Spec: closing the sole pane uses the workspace's existing last-tab inbox fallback.
  it("closes the single pane to the existing inbox and retains its closed routes", async () => {
    const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
    const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "pane-inbox");
    const detach = controller.attach();
    controller.open(controller.getSnapshot().activeTab, "/workflows", "newTab");
    await act(async () => {
      root.render(createElement(TabLayoutView, { controller, tabRoutes: { inProject: [], outside: [] } }));
      await Promise.resolve();
    });
    await act(async () => {
      host.querySelector<HTMLButtonElement>(".app-tab-strip-buttons > button:last-child")?.click();
      await Promise.resolve();
    });
    expect(controller.getSnapshot().openRoutes).toEqual(["/threads"]);
    expect(controller.getSnapshot().recentlyClosed.map(({ route }) => route)).toEqual(["/workflows", "/documents"]);
    detach();
  });

  // Spec: Johannes, 30 Nov 14:47 (IM-SHELL): the strip keeps only + and x, which "could move tothe right of the right
  // most tab"; the "v" goes "completely". So each strip has exactly those two, with no menu, and they sit in the
  // strip's button bar, which follows its tab row (workspace-tabs.css), never inside the row that scrolls its tabs.
  it("gives each strip only + and x, right after its tab row and outside its scrolling part", async () => {
    await i18n.changeLanguage("de");
    const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
    const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "strip-buttons");
    const detach = controller.attach();
    controller.open(controller.getSnapshot().activeTab, "/workflows", "beside");
    await act(async () => {
      root.render(createElement(TabLayoutView, { controller, tabRoutes: { inProject: [], outside: [] } }));
      await Promise.resolve();
    });
    const strips = [...host.querySelectorAll<HTMLElement>(".flexlayout__tabset_tabbar_outer")];
    expect(strips).toHaveLength(2);
    for (const strip of strips) {
      const buttons = [...strip.querySelectorAll<HTMLButtonElement>(".app-tab-strip-buttons button")];
      expect(buttons.map((button) => button.getAttribute("aria-label"))).toEqual([
        "Neuer Tab",
        "Tabs in diesem Bereich schließen",
      ]);
      expect(strip.querySelector("[aria-haspopup]:not(.flexlayout__tab_button_overflow)")).toBeNull();
      const bar = strip.querySelector(".app-tab-strip-buttons")?.closest(".flexlayout__tab_toolbar");
      expect(bar?.previousElementSibling?.classList.contains("flexlayout__mini_scrollbar_container")).toBe(true);
      expect(strip.querySelector(".flexlayout__tabset_tabbar_inner .app-tab-strip-buttons")).toBeNull();
    }
    detach();
  });

  // Spec: Johannes, 2 Dec 15:33, which hidden-tab controls stay: "Keep » N, one on phone". A wide strip keeps
  // FlexLayout's "» N"; a phone (the shell's phone layout, below 640 px) has only the top bar's "N ⌄", so the strip's
  // own "» N" never shows there.
  it.each([
    [390, "none"],
    [639, "none"],
    [640, ""],
    [1440, ""],
  ] as const)('at %i px the strip\'s "» N" has display %j', (width, display) => {
    const style = document.createElement("style");
    style.textContent = fs.readFileSync(
      path.resolve(import.meta.dirname, "../../../theme/base/workspace-tabs.css"),
      "utf8",
    );
    document.head.append(style);
    // happy-dom's own handle on the window it simulates.
    (
      window as unknown as { happyDOM: { setViewport: (size: { width: number; height: number }) => void } }
    ).happyDOM.setViewport({ width, height: 800 });
    host.innerHTML = '<div class="app-tabs"><button class="flexlayout__tab_button_overflow">» 3</button></div>';
    const overflow = host.querySelector(".flexlayout__tab_button_overflow");
    if (overflow === null) throw new Error("missing overflow button");
    expect(getComputedStyle(overflow).display === "none" ? "none" : "").toBe(display);
    style.remove();
  });

  // Spec: SH-1a: each group's + opens the new-tab page in that group; its choices are in the project of the strip's
  // tab, not of the group worked in (Sol review P2 2, 30 Nov).
  it("opens the new-tab page in the strip's group and project, even when another group is active", async () => {
    await i18n.changeLanguage("en");
    const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/p/project-a/documents"] });
    const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "sh1-test");
    const detach = controller.attach();
    const first = controller.getSnapshot().activeTab;
    controller.open(first, "/p/project-b/workflows", "beside");
    const other = tabsOf(controller.model).find((tab) => tab.getId() !== first);
    if (other === undefined) throw new Error("missing second group");
    const target = other.getParent()?.getId();
    await act(async () => {
      root.render(createElement(TabLayoutView, { controller, tabRoutes: { inProject: [], outside: [] } }));
      await Promise.resolve();
    });
    expect(host.querySelectorAll('[role="tab"] .flexlayout__tab_button_leading svg')).toHaveLength(2);
    const plus = host.querySelectorAll<HTMLButtonElement>('button[aria-label="New tab"]');
    expect(plus).toHaveLength(2);
    await act(async () => {
      plus[1]?.click();
      await Promise.resolve();
    });
    expect(controller.getSnapshot().activeLocation.pathname).toBe("/new-tab");
    expect(controller.getSnapshot().activeLocation.search).toBe("?project=project-b");
    expect(controller.model.getNodeById(controller.getSnapshot().activeTab)?.getParent()?.getId()).toBe(target);
    detach();
  });

  // Spec: IM-RULES and SH-1a: keyboard focus on the tab itself shows its title through the shared hint.
  it("shows the title hint when the library's tab receives keyboard focus", async () => {
    await i18n.changeLanguage("en");
    const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
    const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "sh1-focus");
    await act(async () => {
      root.render(createElement(TabLayoutView, { controller, tabRoutes: { inProject: [], outside: [] } }));
      await Promise.resolve();
    });
    await act(async () => {
      host.querySelector<HTMLElement>('[role="tab"]')?.focus();
      await Promise.resolve();
    });
    expect(document.querySelector(".app-anchored-tooltip")?.textContent).toBe("Documents");
    await act(async () => {
      host.querySelector<HTMLElement>('[role="tab"]')?.blur();
      await Promise.resolve();
    });
    expect(document.querySelector(".app-anchored-tooltip")).toBeNull();
  });

  // Spec: F154 oversight item 3 (orchestrator, 3 Nov 16:46): a result's own tabs (Overview, Provenance) showed an
  // empty hint box once one had focus: the workspace took every tab inside its panes for one of its own. Only the
  // workspace's tabs show their title on focus; a page's tabs inside a pane are the page's.
  it("leaves the tabs of a page inside a pane to the page", async () => {
    await i18n.changeLanguage("en");
    const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
    const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "f154-page-tab");
    await act(async () => {
      root.render(createElement(TabLayoutView, { controller, tabRoutes: { inProject: [], outside: [] } }));
      await Promise.resolve();
    });
    const pane = host.querySelector('[role="tabpanel"]');
    if (pane === null) throw new Error("no pane shown");
    const pageTab = document.createElement("button");
    pageTab.setAttribute("role", "tab");
    pageTab.textContent = "Provenance";
    pane.append(pageTab);
    await act(async () => {
      pageTab.focus();
      await Promise.resolve();
    });
    expect(document.activeElement).toBe(pageTab);
    expect(document.querySelector(".app-anchored-tooltip")).toBeNull();
  });

  it("keeps every group in view when a tab is double-clicked, so a drag to an edge can still split", async () => {
    const model = freshLayout("/workflows");
    const [workflows] = tabsOf(model);
    if (workflows === undefined) throw new Error("no first tab");
    const beside = showBeside(model, workflows, "/threads", false);
    if (beside === null) throw new Error("no group beside");
    model.doAction(beside);
    await render(model);
    const tab = [...host.querySelectorAll(".flexlayout__tab_button")].find((button) =>
      button.textContent.includes("/workflows"),
    );
    if (tab === undefined) throw new Error("no /workflows tab shown");

    // A maximized group hid the others, and FlexLayout takes no split while one is (29 Oct).
    await act(async () => {
      tab.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
      await Promise.resolve();
    });
    expect(model.getMaximizedTabset()?.getId()).toBeUndefined();
  });
});

// Spec: opening an address shows that address (merge gate d32ead503, visible-ids): a section's tab that moved on to
// another page of the section is not the section's page; only `/threads` itself becomes Start work (F108).
describe("the tab an address opens on", () => {
  it("is the Runs tab whose /threads became Start work (F108)", () => {
    const model = freshLayout("/p/fictional-project/threads/new?request=r-1");
    expect(tabOnPlace(model, "/threads", "fictional-project")).toBe(tabsOf(model)[0]);
    // is not a section's tab that shows another page of the section.
    {
      const model = freshLayout("/p/fictional-project/data-model/instances/t-1/4");
      expect(tabOnPlace(model, "/p/fictional-project/data-model", null)).toBeNull();
    }
  });
});
