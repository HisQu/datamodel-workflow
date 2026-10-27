/**
 * The workspace owner's public contract (web-app.md WA-10, built provisionally, awaiting
 * acceptance). One owner places every page: features ask it to open a route, and never
 * render another app route beside their own or write layout state. The address codec, the
 * frame bridge and the width rules stay private to `shell/workspace/`.
 */

/**
 * A path of this app, built by `appPaths`: it carries exact versions, segment references
 * and entry anchors (`/documents/<id>@<version>#<segment>`, `/threads/<id>#12`). Paths
 * outside the app (`//host`, a scheme) are refused.
 */
export type AppPath = string;

/** The two panes: `main` is the address and shows on the left (L), `side` is the split's second pane (R). */
export type PaneId = "main" | "side";

/**
 * Where `open` puts a route: `active` replaces the pane the call comes from; `beside`
 * replaces the other pane, or, with the split closed, asks once "Open in split view?".
 */
export type Placement = "active" | "beside";

export interface OpenOptions {
  readonly placement: Placement;
}

/** The split view's commands. They never ask: `open` replaces the other pane or creates it. */
export interface SplitCommands {
  /** Whether a second pane is open. */
  readonly isOpen: boolean;
  /** Shows `route` in the pane other than the caller's, opening the split if it is closed. */
  readonly open: (route: AppPath) => void;
  /** Closes the second pane; the main pane stays. */
  readonly close: () => void;
  /** Exchanges the two panes' routes. */
  readonly swap: () => void;
}

export interface Workspace {
  /** The pane the calling component renders in. */
  readonly pane: PaneId;
  /** The pane last worked in: the one a click on a section replaces. */
  readonly activePane: PaneId;
  /** Opens `route`; `placement` defaults to `active`. Replacing a pane with an unsaved draft asks through the draft guard. */
  readonly open: (route: AppPath, options?: OpenOptions) => void;
  readonly split: SplitCommands;
}

export interface PaneQueryOptions {
  /** Replace the current history entry instead of adding one. */
  readonly replace?: boolean;
}

/**
 * A page's own query, as `useSearchParams` gives it, without the workspace's layout. The
 * setter changes only the page's query; the owner merges it with the layout in one step.
 */
export type PaneQuery = readonly [
  query: URLSearchParams,
  setQuery: (next: URLSearchParams | Readonly<Record<string, string>>, options?: PaneQueryOptions) => void,
];
