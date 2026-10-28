import { useCallback, useEffect, useMemo, useRef } from "react";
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
import DetourBack from "./detour/DetourBack";
import Sidebar from "./Sidebar";
import { useSidebarOpen } from "./sidebarLayout";
import TopBar from "./TopBar";
import { isSidePane } from "./workspace/frameBridge";
import OpenInSplitQuestion from "./workspace/OpenInSplitQuestion";
import { PaneSidebarContext } from "./workspace/paneSidebar";
import SidePaneFrame from "./workspace/SidePaneFrame";
import { useSidebarLayout } from "./workspace/sidebarLayoutPreference";
import { useSidePaneBridge } from "./workspace/useSidePaneBridge";
import { useWorkspaceOwner } from "./workspace/useWorkspaceOwner";
import { WorkspaceContext } from "./workspace/workspaceContext";

/** Whether this window is the split view's second pane; it doesn't change while the app runs. */
const IN_SIDE_PANE = isSidePane();

/**
 * The working app (web-app.md WA-10): one top bar over the whole width, and under it one or
 * two panes, each with its sidebar and its routed page. The workspace owner places every
 * page; the second pane is this app in a frame, without a top bar. A page's pane is a size
 * container, so a page can lay out by the room it has (`pane-md:`, `pane-lg:`). The one live
 * socket for Threads belongs to the shell, so the sidebar and the pages share it.
 *
 * Scrolling (F45): each pane's page and sidebar scroll on their own; the window never does.
 * Everything around them clips (`overflow-clip`) instead of hiding overflow: a hidden overflow
 * can still be scrolled by code, and a page's `scrollIntoView` scrolls every container around
 * it, also the main window's around the second pane's frame. `app-workspace` clips the
 * document too (theme/base/layout.css): an overlay placed below the window made it taller, and
 * a wheel at the end of a pane's list then scrolled the whole layout away.
 */
const SHELL_CLASS = "app-workspace app-shell h-dvh overflow-clip";
export default function AppShell() {
  return (
    <ProjectProvider>
      <ItemNameProvider>
        <SourceDocumentProvider>
          <CorpusSelectionProvider>
            <ThreadLiveProvider>
              {/* One guard for unsaved drafts over the pages and the top bar: leaving through the account menu asks too. */}
              <UnsavedDraftGuard>{IN_SIDE_PANE ? <SidePaneLayout /> : <MainLayout />}</UnsavedDraftGuard>
            </ThreadLiveProvider>
          </CorpusSelectionProvider>
        </SourceDocumentProvider>
      </ItemNameProvider>
    </ProjectProvider>
  );
}

function MainLayout() {
  const { t } = useTranslation();
  const owner = useWorkspaceOwner();
  const sidebarLayout = useSidebarLayout();
  const { side, active, frame } = owner.state;
  const splitOpen = side !== null;
  // Below 1024 px one pane shows, the active one; the other stays loaded where it was.
  const narrowHides = (pane: "main" | "side") => splitOpen && !owner.wide && active !== pane;
  const outlined = (pane: "main" | "side") => splitOpen && active === pane;
  const { activate } = owner;
  const activateMain = useCallback(() => { activate("main"); }, [activate]);

  return (
    <WorkspaceContext.Provider value={owner.binding}>
      <IssueReportProvider>
        <div className={`${SHELL_CLASS} flex flex-col`}>
          <TopBar owner={owner} />
          <div className="min-h-0 flex-1 overflow-clip">
            <ResizableSplitPane
              storageKey="dmw.split.app"
              ariaLabel={t("shell.split.resize")}
              defaultLeftWidth={55}
              minLeftWidth={25}
              maxLeftWidth={75}
              minLeftPaneSize="320px"
              className="h-full"
              leftPaneClassName={classNames("min-h-0 overflow-clip", narrowHides("main") && "hidden", outlined("main") && "app-pane-active")}
              rightPaneClassName={classNames("app-side-page-pane min-h-0 overflow-clip border-l", narrowHides("side") && "hidden", outlined("side") && "app-pane-active")}
              rightShown={splitOpen}
              left={
                <PaneLayout
                  inSidePane={false}
                  sidebarAllowed={sidebarLayout === "eachPane" || !splitOpen || active === "main"}
                  onActivate={activateMain}
                />
              }
              right={<SidePaneFrame frame={frame} frameRef={owner.frameRef} />}
            />
          </div>
        </div>
        {owner.question === null ? null : <OpenInSplitQuestion answer={owner.answer} />}
      </IssueReportProvider>
    </WorkspaceContext.Provider>
  );
}

/** The second pane, inside its frame: a sidebar and the page, no top bar (WA-10). */
function SidePaneLayout() {
  const bridge = useSidePaneBridge();
  const sidebarLayout = bridge.settings?.sidebarLayout ?? "eachPane";
  const active = bridge.settings?.active ?? false;
  return (
    <WorkspaceContext.Provider value={bridge.binding}>
      <IssueReportProvider>
        <div className={SHELL_CLASS}>
          <PaneLayout inSidePane sidebarAllowed={sidebarLayout === "eachPane" || active} onActivate={null} />
        </div>
      </IssueReportProvider>
    </WorkspaceContext.Provider>
  );
}

interface PaneLayoutProps {
  inSidePane: boolean;
  /** "Only the active pane's sidebar" hides it in the other pane (I-6). */
  sidebarAllowed: boolean;
  /** A click or keyboard focus in the pane makes it active; the frame reports its own. */
  onActivate: (() => void) | null;
}

function PaneLayout({ inSidePane, sidebarAllowed, onActivate }: PaneLayoutProps) {
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useSidebarOpen(inSidePane);
  const paneRef = useRef<HTMLDivElement>(null);
  // Pages outside the sections (projects, items, the profile) and sections without a sidebar have nothing for it.
  const section = sidebarSectionOfPath(location.pathname);
  const paneSidebar = useMemo(() => ({ isOpen: sidebarOpen, open: () => { setSidebarOpen(true); } }), [sidebarOpen, setSidebarOpen]);

  useEffect(() => {
    const pane = paneRef.current;
    if (pane === null || onActivate === null) {
      return undefined;
    }
    pane.addEventListener("pointerdown", onActivate, true);
    pane.addEventListener("focusin", onActivate, true);
    return () => {
      pane.removeEventListener("pointerdown", onActivate, true);
      pane.removeEventListener("focusin", onActivate, true);
    };
  }, [onActivate]);

  return (
    <div ref={paneRef} className="flex h-full min-h-0 overflow-clip">
      {section === null || !sidebarAllowed ? null : <Sidebar open={sidebarOpen} section={section} onOpenChange={setSidebarOpen} />}
      <main className="app-main min-h-0 min-w-0 flex-1 overflow-auto px-6 [container-type:inline-size]">
        <PaneSidebarContext.Provider value={paneSidebar}>
          {/* One back control for every detour page, in the frame rather than per page (F87, F80). */}
          <DetourBack />
          <Outlet />
        </PaneSidebarContext.Provider>
      </main>
    </div>
  );
}
