import { createPath, type DataRouter } from "react-router";
import { activeTab, tabPlace, tabsOf, type TabLayoutModel, type TabNode } from "./tabs/tabLayout";
import { pathParts, projectOfAddress } from "./workspaceAddress";
import type { AppPath, TabId, WorkspaceSnapshot } from "./workspaceTypes";

/** What the snapshot is read from: the layout, and the controller's own state beside it. */
export interface SnapshotSources {
  readonly model: TabLayoutModel;
  /** Where a tab is now: its router's location, or its route in the layout. */
  readonly routeOf: (tab: TabNode) => AppPath;
  readonly routerOf: (id: TabId) => DataRouter | undefined;
  /** The route a tab shows when it has none: the start page. */
  readonly startPage: AppPath;
  readonly contentPlacement: WorkspaceSnapshot["contentPlacement"];
  readonly recentlyClosed: WorkspaceSnapshot["recentlyClosed"];
}

/** A tab router's matched routes, as `useMatches` gives them in a page. */
function matchesOf(router: DataRouter | undefined): WorkspaceSnapshot["activeMatches"] {
  return router?.state.matches.map(({ route }) => ({ route: { id: route.id }, handle: route.handle as unknown })) ?? [];
}

/** What the window's chrome and the tabs read now. */
export function snapshotOf(sources: SnapshotSources): WorkspaceSnapshot {
  const { model, startPage } = sources;
  const tab = activeTab(model);
  const route = tab === null ? startPage : sources.routeOf(tab);
  const tabs = tabsOf(model);
  return {
    contentPlacement: sources.contentPlacement,
    activeTab: tab?.getId() ?? "",
    activeLocation: pathParts(route),
    activeMatches: matchesOf(tab === null ? undefined : sources.routerOf(tab.getId())),
    openRoutes: tabs.map((open) => tabPlace(open)?.route ?? startPage),
    tabNames: tabs.map((open) => open.getName()),
    closedSidebars: tabs.filter((open) => tabPlace(open)?.sidebarClosed === true).map((closed) => closed.getId()),
    recentlyClosed: sources.recentlyClosed,
    tabProjects: Object.fromEntries(
      tabs.map((open) => [open.getId(), projectOfAddress(tabPlace(open)?.route ?? startPage)]),
    ),
    activeProject: tab === null ? null : projectOfAddress(route),
  };
}

/** Whether two snapshots show the same: then readers aren't told. */
export function sameSnapshot(next: WorkspaceSnapshot, current: WorkspaceSnapshot): boolean {
  return (
    next.contentPlacement === current.contentPlacement &&
    next.activeTab === current.activeTab &&
    createPath(next.activeLocation) === createPath(current.activeLocation) &&
    next.activeMatches.map(({ route }) => route.id).join() ===
      current.activeMatches.map(({ route }) => route.id).join() &&
    next.openRoutes.join("\n") === current.openRoutes.join("\n") &&
    next.tabNames.join("\n") === current.tabNames.join("\n") &&
    next.closedSidebars.join() === current.closedSidebars.join() &&
    next.recentlyClosed === current.recentlyClosed &&
    JSON.stringify(next.tabProjects) === JSON.stringify(current.tabProjects) &&
    next.activeProject === current.activeProject
  );
}
