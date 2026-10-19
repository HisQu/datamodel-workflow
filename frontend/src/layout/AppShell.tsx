import { Outlet, useLocation } from "react-router";
import ComingInMilestone from "../milestones/ComingInMilestone";
import { useSession } from "../session/sessionContext";
import { classNames } from "../ui/styles/classNames";
import { sectionOfPath } from "./appSections";
import Sidebar from "./Sidebar";
import { SIDEBAR_WIDTH_CLASS, useSidebarOpen } from "./sidebarLayout";
import TopBar from "./TopBar";

/** The working app: top bar with the sections, the sidebar, and the routed page. */
export default function AppShell() {
  const location = useLocation();
  const { session } = useSession();
  const [sidebarOpen, setSidebarOpen] = useSidebarOpen();
  const section = sectionOfPath(location.pathname);

  return (
    <div className="app-shell flex h-screen overflow-hidden">
      <TopBar sidebarOpen={sidebarOpen} onOpenSidebar={() => { setSidebarOpen(true); }} />
      <Sidebar open={sidebarOpen} section={section} onClose={() => { setSidebarOpen(false); }} />
      <main
        className={classNames(
          "app-main flex-1 overflow-auto px-6 pt-16 transition-all duration-300 ease-in-out",
          sidebarOpen ? SIDEBAR_WIDTH_CLASS.mainOffset : "ml-0",
        )}
      >
        {session.status === "accountsUnavailable" ? (
          <ComingInMilestone feature="accounts" compact={true} className="app-text-muted border-b border-[var(--app-border)] py-2 text-xs" />
        ) : null}
        <Outlet />
      </main>
    </div>
  );
}
