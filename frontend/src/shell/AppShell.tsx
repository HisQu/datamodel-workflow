import IssueReportProvider from "../features/issueReports/IssueReportProvider";
import SourceDocumentProvider from "../features/sources/document/SourceDocumentProvider";
import ThreadLiveProvider from "../features/threads/live/ThreadLiveProvider";
import ProjectProvider from "../projects/ProjectProvider";
import ProjectScopeProvider from "../projects/ProjectScopeProvider";
import NewerBuildNotice from "../serverStatus/NewerBuildNotice";
import TopBar from "./TopBar";
import ChromeRouter from "./workspace/ChromeRouter";
import TabLayoutView from "./workspace/tabs/TabLayoutView";
import { useWorkspaceOwner } from "./workspace/useWorkspaceOwner";
import type { WorkspaceWindow } from "./workspace/workspaceController";
import { WorkspaceContext } from "./workspace/workspaceContext";
import type { TabRoutes } from "./workspace/workspaceTypes";

interface AppShellProps {
  readonly browser: WorkspaceWindow;
  /** The pages a work tab routes. */
  readonly tabRoutes: TabRoutes;
  readonly accountId: string;
}

/**
 * The working app (web-app.md WA-10, F90): one top bar over the whole width and the work tabs
 * in groups under it; each tab draws its own section's sidebar in its pane. The workspace
 * owner places every page; the window has no router of its own here, each tab has one. The
 * providers sit above every tab, so the tabs share one live socket for Threads and one set of
 * caches; what belongs to a project is in each tab's own project scope (Q-37), and the top
 * bar's is the active tab's, which shares its reads (`ProjectProvider`).
 *
 * Scrolling (F45): each tab's page and sidebar scroll on their own; the window never does.
 * Everything around them clips (`overflow-clip`) instead of hiding overflow: a hidden overflow
 * can still be scrolled by code, and a page's `scrollIntoView` scrolls every container around
 * it. `app-workspace` clips the document too (theme/base/layout.css).
 */
export default function AppShell(props: AppShellProps) {
  return (
    <SourceDocumentProvider>
      <ThreadLiveProvider>
        <Workspace {...props} />
      </ThreadLiveProvider>
    </SourceDocumentProvider>
  );
}

function Workspace({ browser, tabRoutes, accountId }: AppShellProps) {
  const owner = useWorkspaceOwner(browser, accountId);

  return (
    <ProjectProvider workedIn={owner.snapshot.activeProject} onKept={owner.controller.keepWorkProject}>
      <WorkspaceContext.Provider value={owner.chrome}>
        <ProjectScopeProvider projectId={owner.snapshot.activeProject} outOfReach={null}>
          <IssueReportProvider>
            <div className="app-workspace app-shell flex h-dvh flex-col overflow-clip">
              <ChromeRouter owner={owner}>
                <TopBar owner={owner} />
              </ChromeRouter>
              <NewerBuildNotice />
              <div className="app-tabs relative min-h-0 min-w-0 flex-1">
                <TabLayoutView controller={owner.controller} tabRoutes={tabRoutes} />
              </div>
            </div>
          </IssueReportProvider>
        </ProjectScopeProvider>
      </WorkspaceContext.Provider>
    </ProjectProvider>
  );
}
