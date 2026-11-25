// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryRouter, createPath, type DataRouter } from "react-router";
import { rememberLastProject } from "../../projects/lastProject";
import { WorkspaceController } from "./workspaceController";

vi.mock("../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));

const STORAGE_KEY = "dmw.workspace.tabs.fictional-account";
const PAGE_ROUTES = [{ path: "*", element: null }];

/** The window, as `App` gives it: one router whose catch-all is the workspace; `/login` is the window's own. */
function windowAt(path: string) {
  const router = createMemoryRouter([{ id: "workspace", path: "*" }, { path: "/login" }], { initialEntries: [path] });
  return { router, isWorkspacePath: (candidate: string) => !candidate.startsWith("/login") };
}

/** Starts the owner and mounts every tab's router, as each `TabHost` does when its tab shows. */
function start(path: string, openContentInNewTab = true) {
  const browser = windowAt(path);
  const controller = new WorkspaceController(browser, STORAGE_KEY, openContentInNewTab);
  const detach = controller.attach();
  const routers = new Map<string, DataRouter>();
  const mountAll = () => {
    for (const { id } of controller.listTabs()) {
      if (routers.has(id)) continue;
      const route = controller.model.getNodeById(id)?.toJson() as { config: { route: string } };
      const router = createMemoryRouter(PAGE_ROUTES, { initialEntries: [route.config.route] });
      routers.set(id, router);
      controller.mountTab(id, router);
    }
  };
  mountAll();
  const address = () => createPath(browser.router.state.location);
  const active = () => controller.getSnapshot().activeTab;
  const tabRouter = (id: string) => {
    const router = routers.get(id);
    if (router === undefined) throw new Error(`tab ${id} is not mounted`);
    return router;
  };
  return { browser, controller, detach, mountAll, address, active, tabRouter };
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));
const groupCount = (controller: WorkspaceController) => {
  let count = 0;
  controller.model.visitNodes((node) => { if (node.getType() === "tabset") count += 1; });
  return count;
};

afterEach(() => { localStorage.clear(); });

describe("the workspace owner (F90)", () => {
  // Spec: Johannes, 5 Nov 17:51: content opens in a new tab by default, or replaces the
  // calling page when that account preference is off; explicit Open beside stays beside.
  it.each([false, true])("content opening follows the account choice (new tab: %s)", async (inNewTab) => {
    const { controller, active, address, mountAll } = start("/documents", inNewTab);
    const caller = active();
    controller.workspaceOf(caller, true).open("/documents/letter@v1", { placement: "content" });
    mountAll();
    await settle();
    expect(address()).toBe("/documents/letter@v1");
    expect(controller.listTabs().map(({ name }) => name)).toEqual(inNewTab
      ? ["/documents", "/documents/letter@v1"] : ["/documents/letter@v1"]);
    expect(groupCount(controller)).toBe(1);
    expect(active() === caller).toBe(!inNewTab);
    controller.workspaceOf(active(), true).open("/items/read@v1", { placement: "beside" });
    expect(groupCount(controller)).toBe(2);
  });

  // Spec: as at the start, a link opens its page once: a tab already on it is focused (#224:
  // a Run opened again from the import's summary got a second tab).
  it.each([false, true])("focuses the tab a content link's page is open in, adding none (new tab: %s)", async (inNewTab) => {
    const { controller, active, address, mountAll } = start("/threads/t-1", inNewTab);
    const run = active();
    controller.workspaceOf(run, true).open("/documents", { placement: "newTab" });
    mountAll();
    await settle();
    const documents = active();

    controller.workspaceOf(documents, true).open("/threads/t-1", { placement: "content" });
    await settle();

    expect(controller.listTabs().map(({ name }) => name)).toEqual(["/threads/t-1", "/documents"]);
    expect([active(), address()]).toEqual([run, "/threads/t-1"]);
  });

  // Spec: the account choice applies to existing tabs, while in-place opens retain draft guards.
  it("uses an updated content choice and keeps an unsaved draft until its guard agrees", async () => {
    const { controller, active, address, tabRouter } = start("/documents");
    const caller = active();
    controller.setContentOpensInNewTab(false);
    const tab = tabRouter(caller);
    tab.getBlocker("draft", () => true);
    controller.workspaceOf(caller, true).open("/items/read@v1", { placement: "content" });
    await settle();
    expect(address()).toBe("/documents");
    tab.state.blockers.get("draft")?.proceed?.();
    await settle();
    tab.deleteBlocker("draft");
    expect(address()).toBe("/items/read@v1");
    expect(controller.listTabs()).toHaveLength(1);
    controller.setContentOpensInNewTab(true);
    controller.workspaceOf(caller, true).open("/documents/letter@v1", { placement: "content" });
    expect(controller.listTabs()).toHaveLength(2);
  });

  // Spec: SH-1a accepted design: closed routes persist with the layout and reopen in the chosen group.
  it("remembers a guarded close only when accepted, saves it, and reopens its exact route in the caller's group", () => {
    const { controller, active, detach } = start("/documents/example@v1?view=source#entry-2");
    const document = active();
    controller.setTitle(document, "Example 12");
    controller.open(document, "/workflows", "beside");
    const other = controller.listTabs().find(({ id }) => id !== document)?.id;
    if (other === undefined) throw new Error("missing group beside");
    let accept: (() => void) | undefined;
    controller.guardTab(document, (close) => { accept = close; });
    controller.close(document);
    expect(controller.getSnapshot().recentlyClosed).toEqual([]);
    accept?.();
    expect(controller.getSnapshot().recentlyClosed).toEqual([{ route: "/documents/example@v1?view=source#entry-2", name: "Example 12" }]);
    detach();

    const restored = start("/workflows");
    expect(restored.controller.getSnapshot().recentlyClosed).toEqual(controller.getSnapshot().recentlyClosed);
    restored.controller.open(restored.active(), "/profile", "beside");
    const target = restored.controller.listTabs().find(({ name }) => name === "/profile")?.id;
    if (target === undefined) throw new Error("missing target group");
    const group = restored.controller.model.getNodeById(target)?.getParent()?.getId();
    restored.controller.reopenClosed(0, target);
    expect(restored.address()).toBe("/documents/example@v1?view=source#entry-2");
    expect(restored.controller.model.getNodeById(restored.active())?.getParent()?.getId()).toBe(group);
    expect(restored.controller.getSnapshot().recentlyClosed).toEqual([]);
    restored.detach();
  });

  it("keeps a redirect the tab's own router made before registering, as an old address's PaneRedirect does (Sol r2b M1)", async () => {
    const { controller, address, active } = start("/documents");
    controller.open(active(), "/memories", "newTab");
    const fresh = active();
    const router = createMemoryRouter(PAGE_ROUTES, { initialEntries: ["/memories"] });
    await router.navigate("/profile/memories", { replace: true });
    controller.mountTab(fresh, router);
    await settle();
    expect(createPath(router.state.location)).toBe("/profile/memories");
    expect(address()).toBe("/profile/memories");
  });

  it("lets a page move its new tab before the tab registers its router, as /threads does (F108, Sol r2 N1)", async () => {
    const { controller, active } = start("/documents");
    controller.open(active(), "/threads", "newTab");
    const fresh = active();
    // TabHost creates the router at the tab's route, the page's effect moves the tab, then TabHost registers the router.
    const router = createMemoryRouter(PAGE_ROUTES, { initialEntries: ["/threads"] });
    controller.open(fresh, "/threads/new?request=fictional", "active", true);
    controller.mountTab(fresh, router);
    await settle();
    expect(createPath(router.state.location)).toBe("/threads/new?request=fictional");
    expect(router.state.historyAction).toBe("REPLACE");
  });

  it("opens a route in place of the current one, without a step to go back to, when asked to replace (F108)", async () => {
    const { controller, address, active, tabRouter, browser } = start("/documents");
    const first = active();
    await tabRouter(first).navigate("/threads");
    await settle();
    controller.open(first, "/threads/new?request=fictional", "active", true);
    await settle();
    expect(address()).toBe("/threads/new?request=fictional");
    await browser.router.navigate(-1);
    await settle();
    expect(address()).toBe("/documents");
  });

  it("shows the active tab's route in the address, and Back returns across tabs to exactly the previous place (F87)", async () => {
    const { controller, mountAll, address, active, tabRouter, browser } = start("/threads");
    const first = active();
    await tabRouter(first).navigate("/threads/t-1");
    await settle();
    expect(address()).toBe("/threads/t-1");
    controller.open(first, "/threads/t-2", "newTab");
    mountAll();
    await settle();
    expect(address()).toBe("/threads/t-2");
    controller.selectTab(first);
    await settle();
    expect(address()).toBe("/threads/t-1");

    await browser.router.navigate(-1);
    await settle();
    expect(address()).toBe("/threads/t-2");
    expect(active()).not.toBe(first);
    await browser.router.navigate(-1);
    await settle();
    expect([active(), address()]).toEqual([first, "/threads/t-1"]);
    await browser.router.navigate(-1);
    await settle();
    expect([active(), createPath(tabRouter(first).state.location)]).toEqual([first, "/threads"]);
  });

  it("opens a page beside in the neighbouring group, keeps the caller's tab active, and focuses it there when it is open", async () => {
    const { controller, active, address } = start("/threads/t-1");
    const caller = active();
    controller.open(caller, "/items/guideline@v1", "beside");
    controller.open(caller, "/items/guideline@v1", "beside");
    await settle();
    expect(groupCount(controller)).toBe(2);
    expect(controller.listTabs().map(({ name }) => name)).toEqual(["/threads/t-1", "/items/guideline@v1"]);
    expect([active(), address()]).toEqual([caller, "/threads/t-1"]);
  });

  it("on a narrow screen shows the page opened beside, in its own group, and the caller again by Back (E1)", async () => {
    const { controller, active, address, browser } = start("/threads/t-1");
    const caller = active();
    controller.setNarrow(true);
    controller.open(caller, "/items/guideline@v1", "beside");
    await settle();
    expect(groupCount(controller)).toBe(2);
    expect(active()).not.toBe(caller);
    expect(address()).toBe("/items/guideline@v1");
    expect(controller.model.getMaximizedTabset()?.getSelectedNode()?.getId()).toBe(active());
    // Opened again from the caller: the tab beside is focused, not doubled.
    controller.selectTab(caller);
    controller.open(caller, "/items/guideline@v1", "beside");
    await settle();
    expect(controller.listTabs().map(({ name }) => name)).toEqual(["/threads/t-1", "/items/guideline@v1"]);
    expect(address()).toBe("/items/guideline@v1");
    await browser.router.navigate(-1);
    await settle();
    expect([active(), address()]).toEqual([caller, "/threads/t-1"]);
  });

  it("focuses the newest tab of a section on a section click, and opens one where none is (Q3)", () => {
    const { controller, active, mountAll } = start("/threads/t-1");
    controller.open(active(), "/documents", "newTab");
    controller.open(active(), "/threads/t-2", "newTab");
    mountAll();
    const newestThread = active();
    controller.openSection("/documents", false);
    controller.openSection("/threads", false);
    expect(active()).toBe(newestThread);
    controller.openSection("/workflows", false);
    controller.openSection("/threads", true);
    expect(controller.listTabs().map(({ name }) => name)).toEqual(["/threads/t-1", "/documents", "/threads/t-2", "/workflows", "/threads"]);
  });

  it("closes a tab only once its draft guard lets it go, and the last tab gives way to the Threads inbox", async () => {
    const { controller, active } = start("/documents/d-1@v1");
    const release = vi.fn<() => void>();
    controller.guardTab(active(), (close) => { release.mockImplementation(close); });
    controller.close(active());
    expect(controller.listTabs()).toHaveLength(1);
    release();
    await settle();
    expect(controller.listTabs().map(({ name }) => name)).toEqual(["/threads"]);
  });

  it("closes the group's other tabs from the tab menu one by one, and stops at a draft that is kept", () => {
    const { controller, active, mountAll } = start("/threads/t-1");
    const kept = active();
    controller.open(kept, "/threads/t-2", "newTab");
    controller.open(kept, "/threads/t-3", "newTab");
    mountAll();
    const second = controller.listTabs()[1]?.id ?? "";
    controller.guardTab(second, () => undefined);
    controller.closeOthers(kept);
    expect(controller.listTabs().map(({ name }) => name)).toEqual(["/threads/t-1", "/threads/t-2", "/threads/t-3"]);
    controller.guardTab(second, (close) => { close(); });
    controller.closeOthers(kept);
    expect(controller.listTabs().map(({ name }) => name)).toEqual(["/threads/t-1"]);
  });

  // Spec: one place, one tab (IM-SHELL, tab titles). An address that names no project (typed, a bookmark, a link from a
  // tab outside every project) opens a section in the project last worked in (`PlaceGate`): that project's tab on it is
  // focused, at the start and from a content link, and no second tab opens.
  it("focuses the last project's tab on a place an address without a project names, adding none", async () => {
    rememberLastProject("fictional-project");
    const first = start("/p/fictional-project/workflows");
    const schemas = first.active();
    first.controller.open(schemas, "/p/fictional-project/threads", "newTab");
    first.detach();

    const second = start("/workflows");
    expect(second.controller.listTabs().map(({ name }) => name)).toEqual(["/p/fictional-project/workflows", "/p/fictional-project/threads"]);
    expect([second.active(), second.address()]).toEqual([schemas, "/p/fictional-project/workflows"]);

    second.controller.open(second.active(), "/profile", "newTab");
    second.mountAll();
    second.controller.workspaceOf(second.active(), true).open("/threads", { placement: "content" });
    await settle();
    expect(second.controller.listTabs().map(({ name }) => name)).toEqual(["/p/fictional-project/workflows", "/p/fictional-project/threads", "/profile"]);
    expect(second.address()).toBe("/p/fictional-project/threads");
  });

  // Spec: a section's own address is the top bar's section button (Q3): its newest tab in the last project, also one
  // that moved on (`/threads` to Start work, F108).
  it("focuses the last project's newest tab of a section a project-less section address names", () => {
    rememberLastProject("fictional-project");
    const first = start("/p/fictional-project/threads/new?request=r-1");
    const startWork = first.active();
    first.controller.open(startWork, "/p/fictional-project/documents", "newTab");
    first.detach();

    const second = start("/threads");
    expect(second.controller.listTabs().map(({ name }) => name)).toEqual(["/p/fictional-project/threads/new?request=r-1", "/p/fictional-project/documents"]);
    expect(second.active()).toBe(startWork);
  });

  // Spec: a content link to a section from a project's tab is the section button too (Q3), in that project.
  it("focuses the tab's project's newest tab of a section a content link names", async () => {
    const { controller, active, mountAll } = start("/p/fictional-project/threads/new?request=r-1");
    const startWork = active();
    controller.open(startWork, "/p/fictional-project/documents", "newTab");
    mountAll();
    controller.workspaceOf(active(), true).open("/threads", { placement: "content" });
    await settle();
    expect(controller.listTabs()).toHaveLength(2);
    expect(active()).toBe(startWork);
  });

  // Spec: each opening of a preparation makes its own Start key (`request`), but the same work is one tab (IM-SHELL).
  it("focuses the tab preparing the same work when it opens again, and opens other work in its own tab", () => {
    const prepare = (corpus: string, request: string) => `/threads/new?intent=${encodeURIComponent(JSON.stringify({ kind: "import", projectId: "fictional-project", corpusId: corpus, returnTo: "/documents" }))}&request=${request}`;
    const { controller, active, detach } = start("/p/fictional-project/documents", true);
    const documents = active();
    controller.workspaceOf(documents, true).open(prepare("c-1", "r-1"), { placement: "content" });
    const firstImport = active();
    controller.workspaceOf(documents, true).open(prepare("c-1", "r-2"), { placement: "content" });
    expect(controller.listTabs()).toHaveLength(2);
    expect(active()).toBe(firstImport);
    controller.workspaceOf(documents, true).open(prepare("c-2", "r-3"), { placement: "content" });
    expect(controller.listTabs()).toHaveLength(3);
    // Two preparations of the same work, opened side by side on purpose: a reload on the second shows the second.
    controller.open(firstImport, prepare("c-1", "r-4"), "newTab");
    const second = active();
    detach();
    const again = start(`/p/fictional-project${prepare("c-1", "r-4")}`, true);
    expect(again.controller.listTabs()).toHaveLength(4);
    expect(again.active()).toBe(second);
  });

  // Spec: an item may be held by several projects (Q-37): its project-less address opens in the last project, not in
  // another project's tab, and PlaceGate places it.
  it("opens a project-less item address anew rather than in another project's tab on it", () => {
    rememberLastProject("fictional-other");
    const first = start("/p/fictional-project/items/guideline@v1");
    first.detach();
    const second = start("/items/guideline@v1");
    expect(second.controller.listTabs().map(({ name }) => name)).toEqual(["/p/fictional-project/items/guideline@v1", "/items/guideline@v1"]);
  });

  // Spec: a thing's ID names one thing, so a project-less link to it finds its tab in any project, not only the last one.
  it("focuses a thing's tab in another project than the last one, adding none", () => {
    rememberLastProject("fictional-other");
    const first = start("/p/fictional-project/threads/t-1");
    const run = first.active();
    first.controller.open(run, "/p/fictional-other/workflows", "newTab");
    first.detach();

    const second = start("/threads/t-1");
    expect(second.controller.listTabs().map(({ name }) => name)).toEqual(["/p/fictional-project/threads/t-1", "/p/fictional-other/workflows"]);
    expect(second.active()).toBe(run);
  });

  it("restores the saved layout, opens a link as a tab in it, and starts fresh from a layout it can't read", () => {
    const first = start("/threads/t-1");
    first.controller.open(first.active(), "/items/guideline@v1", "beside");
    first.detach();

    const second = start("/documents/d-1@v1");
    expect(groupCount(second.controller)).toBe(2);
    expect(second.controller.listTabs().map(({ name }) => name)).toEqual(["/threads/t-1", "/documents/d-1@v1", "/items/guideline@v1"]);
    second.detach();

    localStorage.setItem(STORAGE_KEY, "{\"layout\": 7}");
    const third = start("/workflows");
    expect(third.controller.listTabs().map(({ name }) => name)).toEqual(["/workflows"]);
  });

  it("keeps each tab's sidebar open or closed as that tab left it, through its moves and a reload (Johannes, 29 Oct)", async () => {
    const first = start("/threads");
    const threads = first.active();
    first.controller.open(threads, "/workflows", "beside");
    first.mountAll();
    const workflows = first.controller.listTabs()[1]?.id ?? "";
    first.controller.setSidebarOpen(threads, false);
    expect(first.controller.getSnapshot().closedSidebars).toEqual([threads]);
    await first.tabRouter(threads).navigate("/threads/t-1");
    first.controller.setTitle(threads, "A fictional Thread");
    await settle();
    expect(first.controller.getSnapshot().closedSidebars).toEqual([threads]);
    first.detach();

    const second = start("/threads/t-1");
    expect(second.controller.getSnapshot().closedSidebars).toEqual([threads]);
    second.controller.setSidebarOpen(threads, true);
    second.controller.setSidebarOpen(workflows, false);
    expect(second.controller.getSnapshot().closedSidebars).toEqual([workflows]);
  });

  it("opens an old split-view link as two groups, the main page active", async () => {
    const { controller, address } = start(`/threads/t-1?split=${encodeURIComponent("/items/guideline@v1")}`);
    await settle();
    expect(groupCount(controller)).toBe(2);
    expect(address()).toBe("/threads/t-1");
  });

  it("sends the window's own pages to the window, outside the workspace, with their state", async () => {
    const { controller, active, address, browser } = start("/threads");
    controller.open(active(), "/login", "newTab");
    await settle();
    expect(address()).toBe("/login");
    expect(controller.listTabs()).toHaveLength(1);
    controller.navigateActive("/login/help", false, { helpReturnTo: "/threads" });
    await settle();
    expect(browser.router.state.location.state).toEqual({ helpReturnTo: "/threads" });
  });

  it("leaves the workspace for the window's own pages only once every tab's drafts are saved or dropped", async () => {
    const { controller, active, address } = start("/threads");
    const release = vi.fn<() => void>();
    controller.guardTab(active(), (close) => { release.mockImplementation(close); });
    controller.navigateActive("/login/help", false, null);
    await settle();
    expect(address()).toBe("/threads");
    release();
    await settle();
    expect(address()).toBe("/login/help");
  });

  it("undoes a Back that a tab's draft guard stops, so the address stays on the page shown", async () => {
    const { tabRouter, active, address, browser } = start("/documents");
    const tab = tabRouter(active());
    await tab.navigate("/documents/d-1@v1");
    await settle();
    tab.getBlocker("draft", () => true);
    await browser.router.navigate(-1);
    await settle();
    expect(createPath(tab.state.location)).toBe("/documents/d-1@v1");
    tab.state.blockers.get("draft")?.reset?.();
    await settle();
    expect(address()).toBe("/documents/d-1@v1");
  });

  it("keeps a Back the draft guard lets through, and the entries before and after it", async () => {
    const { tabRouter, active, address, browser } = start("/threads");
    const tab = tabRouter(active());
    await tab.navigate("/documents");
    await settle();
    await tab.navigate("/documents/d-1@v1");
    await settle();
    tab.getBlocker("draft", () => true);
    await browser.router.navigate(-1);
    await settle();
    tab.state.blockers.get("draft")?.proceed?.();
    await settle();
    tab.deleteBlocker("draft");
    expect([address(), createPath(tab.state.location)]).toEqual(["/documents", "/documents"]);
    await browser.router.navigate(-1);
    await settle();
    expect(address()).toBe("/threads");
    await browser.router.navigate(2);
    await settle();
    expect(address()).toBe("/documents/d-1@v1");
  });

  it("steps back from a page's own Back as the browser does, through a nested detour, and to the fallback with nothing before (F87, TR-A1-03)", async () => {
    const { controller, tabRouter, active, address } = start("/projects");
    const tab = tabRouter(active());
    const back = () => { controller.workspaceOf(active(), true).back("/profile"); };
    await tab.navigate("/profile/connectors");
    await settle();
    await tab.navigate("/connectors/pair");
    await settle();
    back();
    await settle();
    expect([address(), createPath(tab.state.location)]).toEqual(["/profile/connectors", "/profile/connectors"]);
    back();
    await settle();
    expect([address(), createPath(tab.state.location)]).toEqual(["/projects", "/projects"]);
    back();
    await settle();
    expect([address(), createPath(tab.state.location)]).toEqual(["/profile", "/profile"]);
  });

  it("opens a closed tab again as itself, so its earlier entries come back to the same tab", async () => {
    const { controller, active, tabRouter, mountAll, browser } = start("/threads/t-1");
    const first = active();
    await tabRouter(first).navigate("/threads/t-1#4");
    await settle();
    controller.open(first, "/documents", "newTab");
    mountAll();
    await settle();
    controller.close(first);
    await browser.router.navigate(-1);
    await settle();
    await browser.router.navigate(-1);
    await settle();
    expect(controller.listTabs().map(({ name }) => name)).toEqual(["/documents", "/threads/t-1"]);
  });
});
