import { useCallback, useContext, useEffect, useMemo, useState, useSyncExternalStore, type ReactNode } from "react";
import { createMemoryRouter, Outlet, RouterProvider, useLocation } from "react-router";
import { projectBase } from "../../../shared/routing/appPaths";
import { useProjects } from "../../../projects/projectContext";
import ProjectScope from "../../ProjectScope";
import { DraftGuardContext } from "../../../features/processAuthoring/draft/draftGuardContext";
import UnsavedDraftGuard from "../../../features/processAuthoring/draft/UnsavedDraftGuard";
import { sidebarSectionOfPath, type SidebarSectionId } from "../../appSections";
import DetourBack from "../../detour/DetourBack";
import Sidebar from "../../Sidebar";
import { useSidebarOutsideProject } from "../../toDecide";
import { PaneSidebarContext, type PaneSidebar } from "../paneSidebar";
import { usePlaceGate } from "../PlaceGate";
import { EntryValuesContext, newEntryValues } from "../entryState";
import { newThingProjectsCache, ThingProjectsContext } from "../thingProjects";
import type { WorkspaceController } from "../workspaceController";
import { WorkspaceContext, WorkspaceControllerContext } from "../workspaceContext";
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
  const workspace = useMemo(
    () => controller.workspaceOf(tabId, isActive, contentPlacement),
    [controller, tabId, isActive, contentPlacement],
  );
  // Which project holds what the tab names, kept across its moves between projects (`PlaceGate`).
  const [thingProjects] = useState(newThingProjectsCache);
  // What its pages were filled in with, step by step through its history (`useEntryState`).
  const [entryValues] = useState(newEntryValues);
  return (
    <WorkspaceContext.Provider value={workspace}>
      <WorkspaceControllerContext.Provider value={controller}>
        <ThingProjectsContext.Provider value={thingProjects}>
          <EntryValuesContext.Provider value={entryValues}>
            <ProjectScope projectId={project}>
              <TabRouter
                key={project ?? ""}
                controller={controller}
                tabId={tabId}
                project={project}
                tabRoutes={tabRoutes}
              />
            </ProjectScope>
          </EntryValuesContext.Provider>
        </ThingProjectsContext.Provider>
      </WorkspaceControllerContext.Provider>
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
      [
        {
          element: <TabPage controller={controller} tabId={tabId} />,
          children: [...(project === null ? tabRoutes.outside : tabRoutes.inProject)],
        },
      ],
      {
        initialEntries: [controller.startOfTab(tabId)],
        ...(project === null ? {} : { basename: projectBase(project) }),
      },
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
  const openModified = modifiedLinkClick((route, placement) => {
    controller.open(tabId, route, placement);
  });
  // Pages outside the sections (projects, items, the profile) and sections without a sidebar have nothing for it; a tab
  // outside every project has only what waits for the person to decide, in the Runs sidebar, while something waits.
  const inProject = useProjects().selectedProjectId !== null;
  // A place that names a thing shows only in the thing's own project (Q-37): until then the tab shows what the gate says, and no sidebar.
  const held = usePlaceGate();
  const section = sidebarSectionOfPath(useLocation().pathname);
  const keptOpen = useSyncExternalStore(
    controller.subscribe,
    () => !controller.getSnapshot().closedSidebars.includes(tabId),
  );
  // A phone-width window starts with the sidebar closed and opens it over the page, for this window only: the tab
  // keeps its own choice for wider windows (document-view.md §1, 360 px).
  const phone = useSyncExternalStore(subscribeToPhone, isPhone, () => false);
  const [openOnPhone, setOpenOnPhone] = useState(false);
  const sidebarOpen = phone ? openOnPhone : keptOpen;
  const setSidebarOpen = useCallback(
    (open: boolean) => {
      if (phone) setOpenOnPhone(open);
      else controller.setSidebarOpen(tabId, open);
    },
    [phone, controller, tabId],
  );
  const sidebar =
    section === null ? null : (
      <Sidebar open={sidebarOpen} section={section} overlay={phone} onOpenChange={setSidebarOpen} />
    );
  const paneSidebar = useMemo<PaneSidebar>(
    () => ({
      isOpen: sidebarOpen,
      open: () => {
        setSidebarOpen(true);
      },
    }),
    [setSidebarOpen, sidebarOpen],
  );
  return (
    <UnsavedDraftGuard>
      <TabGuard controller={controller} tabId={tabId} />
      <PaneSidebarContext.Provider value={paneSidebar}>
        <div
          className="relative flex h-full min-h-0 overflow-clip"
          onClickCapture={openModified}
          onAuxClickCapture={openModified}
        >
          {section === null || held !== null ? null : inProject ? (
            sidebar
          ) : (
            <OutsideProject section={section}>{sidebar}</OutsideProject>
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

/** Outside every project, the sidebar shows only while `useSidebarOutsideProject` says so; asked there alone. */
function OutsideProject({ section, children }: { section: SidebarSectionId; children: ReactNode }) {
  return useSidebarOutsideProject(section) ? children : null;
}

/** Lends the tab's draft guard to the owner, which asks it before the tab closes. */
function TabGuard({ controller, tabId }: { controller: WorkspaceController; tabId: TabId }) {
  const { requestClose } = useContext(DraftGuardContext);
  useEffect(
    () =>
      controller.guardTab(tabId, (close, kept) => {
        requestClose(close, undefined, kept);
      }),
    [controller, tabId, requestClose],
  );
  return null;
}

/** A window as narrow as a phone's, where a sidebar beside the page would leave the page too little room. */
const PHONE_QUERY = "(max-width: 639px)";
function subscribeToPhone(onChange: () => void): () => void {
  const query = window.matchMedia(PHONE_QUERY);
  query.addEventListener("change", onChange);
  return () => {
    query.removeEventListener("change", onChange);
  };
}
const isPhone = () => window.matchMedia(PHONE_QUERY).matches;
