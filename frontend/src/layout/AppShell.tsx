import { Outlet, useLocation } from "react-router";
import UnsavedDraftGuard from "../features/processAuthoring/draft/UnsavedDraftGuard";
import ItemNameProvider from "../features/items/ItemNameProvider";
import CorpusSelectionProvider from "../features/sources/corpus/CorpusSelectionProvider";
import ThreadLiveProvider from "../features/threads/live/ThreadLiveProvider";
import ProjectProvider from "../projects/ProjectProvider";
import { classNames } from "../ui/styles/classNames";
import { sectionOfPath } from "./appSections";
import Sidebar from "./Sidebar";
import { SIDEBAR_WIDTH_CLASS, useSidebarOpen } from "./sidebarLayout";
import TopBar from "./TopBar";

/**
 * The working app: top bar with the sections and the project, the sidebar, and the routed
 * page. The one live socket for Threads belongs to the shell, so the sidebar and the pages
 * share it.
 */
export default function AppShell() {
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useSidebarOpen();
  const section = sectionOfPath(location.pathname);
  // Pages outside the sections (projects, items, the profile) have nothing for a sidebar.
  const sidebarShown = sidebarOpen && section !== null;

  return (
    <ProjectProvider>
      <ItemNameProvider>
        <CorpusSelectionProvider>
          <ThreadLiveProvider>
            <div className="app-shell flex h-screen overflow-hidden">
              <TopBar
                sidebarOpen={sidebarShown}
                onOpenSidebar={section === null ? null : () => { setSidebarOpen(true); }}
              />
              {section === null ? null : (
                <Sidebar open={sidebarOpen} section={section} onClose={() => { setSidebarOpen(false); }} />
              )}
              <main
                className={classNames(
                  "app-main flex-1 overflow-auto px-6 pt-16 transition-all duration-300 ease-in-out",
                  sidebarShown ? SIDEBAR_WIDTH_CLASS.mainOffset : "ml-0",
                )}
              >
                <UnsavedDraftGuard>
                  <Outlet />
                </UnsavedDraftGuard>
              </main>
            </div>
          </ThreadLiveProvider>
        </CorpusSelectionProvider>
      </ItemNameProvider>
    </ProjectProvider>
  );
}
