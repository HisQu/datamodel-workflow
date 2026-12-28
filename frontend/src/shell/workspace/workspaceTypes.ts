import type { ReactNode } from "react";
import type { DataRouter, Path, RouteObject } from "react-router";
import type { ClosedTab } from "./recentlyClosed";

/**
 * The workspace owner's public contract (web-app.md WA-10, F90).
 * One owner places every page: features ask it to open a route, and
 * never render another app route beside their own or write layout state. The tab layout,
 * its library and the window's history stay private to `shell/workspace/`.
 */

/**
 * A path of this app, built by `appPaths`: it carries exact versions, segment references
 * and entry anchors (`/documents/<id>@<version>#<segment>`, `/threads/<id>#12`). A place a
 * page builds opens in its tab's project; `placeAddress` names another project's (Q-37).
 * Paths outside the app (`//host`, a scheme) are refused.
 */
export type AppPath = string;

/** The window: its one browser router, and which of its paths are the workspace's (F90, WA-10). */
export interface WorkspaceWindow {
  readonly router: DataRouter;
  /** Whether `path` is a workspace page, not one of the window's own (signing in, help). */
  readonly isWorkspacePath: (path: AppPath) => boolean;
}

/** A work tab: one page with its own address and history, in a group of tabs (F90). */
export type TabId = string;

/** What the window's chrome and the tabs read: the tab worked in, where it is, what is open, and which tabs' sidebars are closed. */
export interface WorkspaceSnapshot {
  readonly contentPlacement: "active" | "newTab";
  readonly activeTab: TabId;
  readonly activeLocation: Path;
  /** The active tab's matched routes, whose `handle` names the page's help (WA-6) and more. */
  readonly activeMatches: readonly { readonly route: { readonly id: string }; readonly handle: unknown }[];
  readonly openRoutes: readonly AppPath[];
  /** The open tabs' names, which the narrow screen's tab list shows. */
  readonly tabNames: readonly string[];
  readonly closedSidebars: readonly TabId[];
  readonly recentlyClosed: readonly ClosedTab[];
  /** The project each tab is in, as its address names it (Q-37); `null` outside every project. */
  readonly tabProjects: Readonly<Record<TabId, string | null>>;
  /** The active tab's project: the one the project menu names. */
  readonly activeProject: string | null;
}

/** The pages a work tab routes (Q-37): those in a project, under its `/p/<project>` basename, and those outside every project. */
export interface TabRoutes {
  readonly inProject: readonly RouteObject[];
  readonly outside: readonly RouteObject[];
  /** What a tab shows when its frame, around its pages, fails to render; the pages' own routes name theirs. */
  readonly frameError?: ReactNode;
}

/**
 * Where `open` puts a route: `active` replaces the calling tab's page, as a link does;
 * `newTab` opens a tab beside it in its group; `beside` opens it in the neighbouring group,
 * creating one to the right if there is none. A route already open there is focused.
 * `content` follows the account's Content opens preference, resolved by the workspace owner.
 */
export type Placement = "active" | "newTab" | "beside" | "content";

export interface OpenOptions {
  readonly placement: Placement;
  /** With `active`: become this tab's current place instead of adding a step to its history. */
  readonly replace?: boolean;
  /** With `content`: a tab preparing the same work, whatever its Start key, is focused instead; its opener decides (the import). */
  readonly focusSameWork?: boolean;
}

export interface Workspace {
  /** The resolved content default, for the shared open-action buttons' offer filtering. */
  readonly contentPlacement: "active" | "newTab";
  /** The tab the calling component renders in; outside the tabs, the active one. */
  readonly tab: TabId;
  /** Whether the calling tab is the one worked in: only it answers window-wide keys. */
  readonly isActive: boolean;
  /** Opens `route`; `placement` defaults to `active`. Leaving an unsaved draft asks through its tab's draft guard. */
  readonly open: (route: AppPath, options?: OpenOptions) => void;
  /** The full address `route` opens from the calling tab: a place is in the tab's project (Q-37). For a link's `href` and an address to copy. */
  readonly addressOf: (route: AppPath) => AppPath;
  /** Closes the calling tab, after its draft guard; the last tab gives way to the Threads inbox. */
  readonly close: () => void;
  /** Names the calling tab after its page; `null` goes back to the section's name. Pages use `useTabTitle`. */
  readonly setTitle: (title: string | null) => void;
  /** Leaving the workspace, as signing out does: every tab's draft guard asks in turn, then `then` runs. */
  readonly confirmLeave: (then: () => void) => void;
  /**
   * One step back to the exact previous place, the same step as the browser's Back (F87); with no
   * earlier step in this workspace, the calling tab goes to `fallback`, never out of the app.
   */
  readonly back: (fallback: AppPath) => void;
}

/** What a tab shows (IM-SHELL): its own name, or the preparation's displayed heading and item name. */
export type TabShows =
  | { readonly kind: "thread" | "workflow" | "document" | "other"; readonly name: string }
  | { readonly kind: "preparation"; readonly heading: string; readonly name: string };

export interface PaneQueryOptions {
  /** Replace the current history entry instead of adding one. */
  readonly replace?: boolean;
}

/** A page's own query, as `useSearchParams` gives it. */
export type PaneQuery = readonly [
  query: URLSearchParams,
  setQuery: (next: URLSearchParams | Readonly<Record<string, string>>, options?: PaneQueryOptions) => void,
];
