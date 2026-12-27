// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryRouter, createPath, type DataRouter } from "react-router";
import { WorkspaceController } from "./workspaceController";

vi.mock("../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));

const STORAGE_KEY = "dmw.workspace.tabs.fictional-account";
const PAGE_ROUTES = [{ path: "*", element: null }];
/** The project a tab's address names, read as the address shows it: `/p/<project>/…`. */
const projectIn = (route: string) => /^\/p\/([^/?#]+)/.exec(route)?.[1] ?? null;

/**
 * Starts the owner with `lastProject` as the project last worked in, and mounts every tab's
 * router as `TabHost` does: with its project's basename, and anew when its project changes.
 */
function start(path: string, lastProject: string | null = null) {
  const router = createMemoryRouter([{ id: "workspace", path: "*" }], { initialEntries: [path] });
  const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, STORAGE_KEY, true, lastProject);
  const detach = controller.attach();
  const routers = new Map<
    string,
    { readonly router: DataRouter; readonly project: string | null; readonly unmount: () => void }
  >();
  const mountAll = () => {
    for (const { id } of controller.listTabs()) {
      const route = (controller.model.getNodeById(id)?.toJson() as { config: { route: string } }).config.route;
      const project = projectIn(route);
      const mounted = routers.get(id);
      if (mounted?.project === project) continue;
      mounted?.unmount();
      const tabRouter = createMemoryRouter(PAGE_ROUTES, {
        initialEntries: [controller.startOfTab(id)],
        ...(project === null ? {} : { basename: `/p/${project}` }),
      });
      routers.set(id, { router: tabRouter, project, unmount: controller.mountTab(id, tabRouter) });
    }
  };
  mountAll();
  return {
    controller,
    detach,
    mountAll,
    windowRouter: router,
    address: () => createPath(router.state.location),
    active: () => controller.getSnapshot().activeTab,
    tabRouter: (id: string) => routers.get(id)?.router ?? createMemoryRouter(PAGE_ROUTES),
  };
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

afterEach(() => {
  localStorage.clear();
});

// Spec: Q-37 (decided 20 Oct): "a link must name everything needed to open the same item again (NFR-16), and users
// can work in two projects in two tabs". Each tab's address names its project; nothing a tab opens depends on
// another tab's project or on a project chosen elsewhere.
describe("tabs in projects (Q-37)", () => {
  it("keeps two tabs in two projects, and opens what a page in each names in that tab's own project", async () => {
    const { controller, active, mountAll } = start("/p/project-a/documents");
    const inA = active();
    controller.open(inA, "/p/project-b/threads", "newTab");
    mountAll();
    await settle();
    const inB = active();

    controller.workspaceOf(inA, false).open("/threads/run-1#4");
    controller.workspaceOf(inB, true).open("/documents/letter@v1");
    mountAll();
    await settle();

    expect(controller.getSnapshot().tabProjects).toEqual({ [inA]: "project-a", [inB]: "project-b" });
    expect(controller.getSnapshot().openRoutes).toEqual([
      "/p/project-a/threads/run-1#4",
      "/p/project-b/documents/letter@v1",
    ]);
    // A link's address, to copy or open in a new browser tab, names the page's project too.
    expect(controller.workspaceOf(inA, false).addressOf("/items/step@v2")).toBe("/p/project-a/items/step@v2");
  });

  // Spec: the owner's answer of 19 Nov: "never lose a person's open tabs: if a stored address cannot be resolved,
  // the tab stays with the 'choose the project' page, not dropped".
  // Each tab keeps its address; shown, its page finds the project as an old link's does (PlaceGate).
  it("brings back every tab of a layout saved before Q-37, on its address, and focuses the one the window opens on", async () => {
    const before = start("/documents");
    before.controller.open(before.active(), "/threads/run-1#4", "newTab");
    before.controller.open(before.active(), "/profile", "newTab");
    before.mountAll();
    await settle();
    before.detach();

    const restored = start("/threads/run-1#4", "project-a");
    expect(restored.controller.getSnapshot().openRoutes).toEqual(["/documents", "/threads/run-1#4", "/profile"]);
    expect(restored.address()).toBe("/threads/run-1#4");
  });

  // Spec: A-B18 and review round 1: My memories left the projects, so a tab saved on it in one is the one tab on it,
  // also for someone who can no longer open that project.
  it.each(["/profile/memories", "/p/project-a/profile/memories"])(
    "brings a saved tab of a page that left the projects back without its project, opened on %s",
    async (address) => {
      const before = start("/p/project-a/documents");
      await settle();
      before.detach();
      const saved = (localStorage.getItem(STORAGE_KEY) ?? "").replaceAll("/documents", "/profile/memories");
      const closed = [{ route: "/p/project-a/profile/memories", name: "My memories" }];
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...(JSON.parse(saved) as object), recentlyClosed: closed }));

      const { controller } = start(address);
      expect(controller.getSnapshot().openRoutes).toEqual(["/profile/memories"]);
      expect(controller.getSnapshot().recentlyClosed).toEqual([{ route: "/profile/memories", name: "My memories" }]);
    },
  );

  // Spec: the orchestrator's answer of 19 Nov: the top bar's project menu names the active tab's project, and
  // choosing another moves only that tab.
  it("names the active tab's project, and moves only that tab to another project, on the same section", async () => {
    const { controller, active, mountAll, address } = start("/p/project-a/documents/letter@v1");
    controller.open(active(), "/p/project-a/threads/run-1", "newTab");
    mountAll();
    await settle();
    expect(controller.getSnapshot().activeProject).toBe("project-a");

    controller.moveActiveToProject("project-b");
    mountAll();
    await settle();

    expect(controller.getSnapshot().openRoutes).toEqual(["/p/project-a/documents/letter@v1", "/p/project-b/threads"]);
    expect([controller.getSnapshot().activeProject, address()]).toEqual(["project-b", "/p/project-b/threads"]);
  });

  // Spec: F90 (window history follows the active tab) and the draft guard's promise that a kept draft stays: a Back
  // into another project that the tab's guard refuses leaves the window where the tab is.
  it("steps the window back where the tab is when its draft guard keeps the page against a Back into another project", async () => {
    const { controller, active, mountAll, address, windowRouter } = start("/p/project-a/documents");
    const tab = active();
    controller.moveActiveToProject("project-b");
    mountAll();
    await settle();
    controller.guardTab(tab, (_close, kept) => {
      kept?.();
    });

    await windowRouter.navigate(-1);
    await settle();
    await settle();
    expect([address(), controller.getSnapshot().tabProjects[tab]]).toEqual(["/p/project-b/documents", "project-b"]);
  });

  it("leaves the project for a page outside every project, and takes a full address of the tab's project as its place", async () => {
    const { controller, active, tabRouter, mountAll, address, windowRouter } = start("/p/project-a/documents");
    const tab = active();
    // As a `Link` in the project's router does: the basename comes first. The page it came from stays a step back.
    await tabRouter(tab).navigate("/p/project-a/threads/run-1");
    await settle();
    expect(address()).toBe("/p/project-a/threads/run-1");
    await windowRouter.navigate(-1);
    await settle();
    expect(address()).toBe("/p/project-a/documents");

    // What the link carries comes along into the page outside every project.
    await tabRouter(tab).navigate("/profile", { state: { connectorGuide: "start" } });
    await settle();
    mountAll();
    await settle();
    expect([address(), controller.getSnapshot().tabProjects[tab], tabRouter(tab).state.location.state]).toEqual([
      "/profile",
      null,
      { connectorGuide: "start" },
    ]);
  });
});
