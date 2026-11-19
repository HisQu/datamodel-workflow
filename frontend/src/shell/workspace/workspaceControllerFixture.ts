import { createMemoryRouter, createPath, type DataRouter } from "react-router";
import { projectBase } from "../../shared/routing/appPaths";
import { WorkspaceController } from "./workspaceController";

/** For tests of the workspace owner: where its layout is kept. */
export const STORAGE_KEY = "dmw.workspace.tabs.fictional-account";
const PAGE_ROUTES = [{ path: "*", element: null }];

/** The window, as `App` gives it: one router whose catch-all is the workspace; `/login` is the window's own. */
function windowAt(path: string) {
  const router = createMemoryRouter([{ id: "workspace", path: "*" }, { path: "/login" }], { initialEntries: [path] });
  return { router, isWorkspacePath: (candidate: string) => !candidate.startsWith("/login") };
}

/**
 * Starts the owner and mounts every tab's router, as each `TabHost` does when its tab shows: in
 * its project's basename, and anew when its project changes (Q-37). `lastProject` is the project
 * last worked in, as the projects' owner keeps it.
 */
export function start(path: string, openContentInNewTab = true, lastProject: string | null = null) {
  const browser = windowAt(path);
  const controller = new WorkspaceController(browser, STORAGE_KEY, openContentInNewTab, lastProject);
  const detach = controller.attach();
  const routers = new Map<string, { readonly router: DataRouter; readonly project: string | null; readonly unmount: () => void }>();
  const mountAll = () => {
    for (const { id } of controller.listTabs()) {
      const project = controller.getSnapshot().tabProjects[id] ?? null;
      const mounted = routers.get(id);
      if (mounted !== undefined && mounted.project === project) continue;
      mounted?.unmount();
      const router = createMemoryRouter(PAGE_ROUTES, { initialEntries: [controller.routeOfTab(id)], ...(project === null ? {} : { basename: projectBase(project) }) });
      routers.set(id, { router, project, unmount: controller.mountTab(id, router) });
    }
  };
  mountAll();
  const address = () => createPath(browser.router.state.location);
  const active = () => controller.getSnapshot().activeTab;
  const tabRouter = (id: string) => {
    const mounted = routers.get(id);
    if (mounted === undefined) throw new Error(`tab ${id} is not mounted`);
    return mounted.router;
  };
  return { browser, controller, detach, mountAll, address, active, tabRouter };
}

export const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

export const groupCount = (controller: WorkspaceController) => {
  let count = 0;
  controller.model.visitNodes((node) => { if (node.getType() === "tabset") count += 1; });
  return count;
};
