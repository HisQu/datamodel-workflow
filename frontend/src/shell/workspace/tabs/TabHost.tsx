import { useContext, useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { createMemoryRouter, Outlet, RouterProvider, useLocation } from "react-router";
import { projectBase } from "../../../shared/routing/appPaths";
import { useProjects } from "../../../projects/projectContext";
import ProjectScope from "../../ProjectScope";
import { DraftGuardContext } from "../../../features/processAuthoring/draft/draftGuardContext";
import UnsavedDraftGuard from "../../../features/processAuthoring/draft/UnsavedDraftGuard";
import { sidebarSectionOfPath } from "../../appSections";
import DetourBack from "../../detour/DetourBack";
import Sidebar from "../../Sidebar";
import { PaneSidebarContext, type PaneSidebar } from "../paneSidebar";
import { usePlaceGate } from "../PlaceGate";
import { newThingProjectsCache, ThingProjectsContext } from "../thingProjects";
import type { WorkspaceController } from "../workspaceController";
import { WorkspaceContext } from "../workspaceContext";
import type { TabId, TabRoutes } from "../workspaceTypes";
import { modifiedLinkClick } from "./modifiedLinkClick";

interface TabHostProps {
  readonly controller: WorkspaceController;
  readonly tabId: TabId;
  readonly tabRoutes: TabRoutes;
}

/**
 * One work tab (F90): its project's scope and, inside it, a router of its own. The tab's
 * address names its project (Q-37); when it names another, the tab starts again in that
 * project, with a new router, after its draft guard let it go.
 */
export default function TabHost({ controller, tabId, tabRoutes }: TabHostProps) {
  const project = useSyncExternalStore(controller.subscribe, () => controller.getSnapshot().tabProjects[tabId] ?? null);
  const isActive = useSyncExternalStore(controller.subscribe, () => controller.getSnapshot().activeTab === tabId);
  const contentPlacement = useSyncExternalStore(controller.subscribe, () => controller.getSnapshot().contentPlacement);
  const workspace = useMemo(() => controller.workspaceOf(tabId, isActive, contentPlacement), [controller, tabId, isActive, contentPlacement]);
  // Which project holds what the tab names, kept across its moves between projects (`PlaceGate`).
  const [thingProjects] = useState(newThingProjectsCache);
  return (
    <WorkspaceContext.Provider value={workspace}>
      <ThingProjectsContext.Provider value={thingProjects}>
        <ProjectScope projectId={project}>
          <TabRouter key={project ?? ""} controller={controller} tabId={tabId} project={project} tabRoutes={tabRoutes} />
        </ProjectScope>
      </ThingProjectsContext.Provider>
    </WorkspaceContext.Provider>
  );
}

/**
 * The tab's pages under a memory router of their own, so `useParams`, `Link` and
 * `useNavigate` work in it as in a browser tab, and its draft guard guards it. In a project,
 * the router's basename is the project's (`/p/<project>`), so every place a page builds is in
 * its tab's project. The owner learns where it goes and keeps the window's address and history.
 */
function TabRouter({ controller, tabId, project, tabRoutes }: TabHostProps & { readonly project: string | null }) {
  const [router] = useState(() =>
    createMemoryRouter(
      [{ element: <TabPage controller={controller} tabId={tabId} />, children: [...(project === null ? tabRoutes.outside : tabRoutes.inProject)] }],
      { initialEntries: [controller.startOfTab(tabId)], ...(project === null ? {} : { basename: projectBase(project) }) },
    ),
  );
  useEffect(() => controller.mountTab(tabId, router), [controller, tabId, router]);
  return <RouterProvider router={router} />;
}

/**
 * A tab's frame: its draft guard, its section's sidebar and its page. The sidebar belongs to
 * the tab, so each pane shows its own tab's sidebar, open or closed as that tab keeps it
 * (Johannes, 29 Oct). The page's frame is a size container, so a page lays out by the room
 * beside the sidebar (`pane-md:`, `pane-lg:`); the page and the sidebar scroll on their own (F45).
 */
function TabPage({ controller, tabId }: { controller: WorkspaceController; tabId: TabId }) {
  const openModified = modifiedLinkClick((route, placement) => { controller.open(tabId, route, placement); });
  // Pages outside the sections (projects, items, the profile), sections without a sidebar and a tab outside every project have nothing for it.
  const inProject = useProjects().selectedProjectId !== null;
  // A place that names a thing shows only in the thing's own project (Q-37): until then the tab shows what the gate says, and no sidebar.
  const held = usePlaceGate();
  const section = sidebarSectionOfPath(useLocation().pathname);
  const sidebarOpen = useSyncExternalStore(controller.subscribe, () => !controller.getSnapshot().closedSidebars.includes(tabId));
  const paneSidebar = useMemo<PaneSidebar>(() => ({ isOpen: sidebarOpen, open: () => { controller.setSidebarOpen(tabId, true); } }), [controller, tabId, sidebarOpen]);
  return (
    <UnsavedDraftGuard>
      <TabGuard controller={controller} tabId={tabId} />
      <PaneSidebarContext.Provider value={paneSidebar}>
        <div className="flex h-full min-h-0 overflow-clip" onClickCapture={openModified} onAuxClickCapture={openModified}>
          {section === null || !inProject || held !== null ? null : (
            <Sidebar open={sidebarOpen} section={section} onOpenChange={(open) => { controller.setSidebarOpen(tabId, open); }} />
          )}
          <div className="app-main h-full min-h-0 min-w-0 flex-1 overflow-auto px-6 [container-type:inline-size]">
            {/* One back control for every detour page, in the tab's frame rather than per page (F87, F80). */}
            <DetourBack />
            {held ?? <Outlet />}
          </div>
        </div>
      </PaneSidebarContext.Provider>
    </UnsavedDraftGuard>
  );
}

/** Lends the tab's draft guard to the owner, which asks it before the tab closes. */
function TabGuard({ controller, tabId }: { controller: WorkspaceController; tabId: TabId }) {
  const { requestClose } = useContext(DraftGuardContext);
  useEffect(() => controller.guardTab(tabId, (close, kept) => { requestClose(close, undefined, kept); }), [controller, tabId, requestClose]);
  return null;
}
