import { useTranslation } from "react-i18next";
import { Outlet, useLocation } from "react-router";
import UnsavedDraftGuard from "../features/processAuthoring/draft/UnsavedDraftGuard";
import IssueReportProvider from "../features/issueReports/IssueReportProvider";
import ItemNameProvider from "../features/items/ItemNameProvider";
import SourceDocumentProvider from "../features/sources/document/SourceDocumentProvider";
import CorpusSelectionProvider from "../features/sources/corpus/CorpusSelectionProvider";
import ThreadLiveProvider from "../features/threads/live/ThreadLiveProvider";
import ProjectProvider from "../projects/ProjectProvider";
import ResizableSplitPane from "../ui/layout/ResizableSplitPane";
import { classNames } from "../ui/styles/classNames";
import { sidebarSectionOfPath } from "./appSections";
import Sidebar from "./Sidebar";
import { SIDEBAR_WIDTH_CLASS, useSidebarOpen } from "./sidebarLayout";
import { isSidePane } from "./splitView/sidePane";
import SidePaneFrame from "./splitView/SidePaneFrame";
import { useSidePaneReporting } from "./splitView/useSidePaneReporting";
import { useSplitView } from "./splitView/useSplitView";
import TopBar from "./TopBar";

/** Whether this window is the split view's side page; it doesn't change while the app runs. */
const IN_SIDE_PANE = isSidePane();

/**
 * The working app: top bar with the sections and the project, the sidebar, and the routed
 * page, with a second page beside it when the user splits the view (web-app.md WA-2). The
 * page's pane is a size container, so a page can lay out by the room it has
 * (`pane-md:`, `pane-lg:`) rather than by the window's width. The one live socket
 * for Threads belongs to the shell, so the sidebar and the pages share it.
 */
export default function AppShell() {
  return (
    <ProjectProvider>
      <ItemNameProvider>
        <SourceDocumentProvider>
          <CorpusSelectionProvider>
            <ThreadLiveProvider>
              <IssueReportProvider>
                <ShellLayout />
              </IssueReportProvider>
            </ThreadLiveProvider>
          </CorpusSelectionProvider>
        </SourceDocumentProvider>
      </ItemNameProvider>
    </ProjectProvider>
  );
}

function ShellLayout() {
  const { t } = useTranslation();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useSidebarOpen(IN_SIDE_PANE);
  const split = useSplitView();
  useSidePaneReporting(IN_SIDE_PANE);
  const section = sidebarSectionOfPath(location.pathname);
  // Pages outside the sections (projects, items, the profile) and sections without a
  // sidebar (memories) have nothing for it.
  const sidebarShown = sidebarOpen && section !== null;
  const splitControls = IN_SIDE_PANE || !split.wide ? null : split;
  const sideShown = splitControls !== null && split.frame !== null;

  // One guard for unsaved drafts over the pages and the top bar: leaving through the account menu asks too.
  return (
    <UnsavedDraftGuard>
      <div className="app-shell flex h-screen overflow-hidden">
        <TopBar
          variant={IN_SIDE_PANE ? "side" : "main"}
          sidebarOpen={sidebarShown}
          onOpenSidebar={section === null ? null : () => { setSidebarOpen(true); }}
          split={splitControls}
        />
        {section === null ? null : (
          <Sidebar open={sidebarOpen} section={section} onClose={() => { setSidebarOpen(false); }} />
        )}
        <main
          className={classNames(
            "app-main flex-1 overflow-hidden pt-16 transition-all duration-300 ease-in-out",
            sidebarShown ? SIDEBAR_WIDTH_CLASS.mainOffset : "ml-0",
          )}
        >
          <ResizableSplitPane
            storageKey="dmw.split.app"
            ariaLabel={t("shell.split.resize")}
            defaultLeftWidth={55}
            minLeftWidth={25}
            maxLeftWidth={75}
            minLeftPaneSize="320px"
            className="h-full"
            leftPaneClassName="min-h-0 overflow-auto px-6 [container-type:inline-size]"
            rightPaneClassName="app-side-page-pane min-h-0 border-l"
            rightShown={sideShown}
            left={<Outlet />}
            right={<SidePaneFrame frame={split.frame} frameRef={split.frameRef} />}
          />
        </main>
      </div>
    </UnsavedDraftGuard>
  );
}
