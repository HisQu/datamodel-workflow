/**
 * The workspace owner's public module (web-app.md WA-10, F90). Features import from here only;
 * everything else in `shell/workspace/` is private.
 */
export { usePaneSidebar, type PaneSidebar } from "./paneSidebar";
export { default as TabOpenActions } from "./TabOpenActions";
export { default as WorkspaceLink } from "./WorkspaceLink";
export { useEntryState } from "./entryState";
export { usePaneQuery, usePaneRedirect, useTabTitle, useWorkspace } from "./useWorkspace";
export type {
  AppPath,
  OpenOptions,
  PaneQuery,
  PaneQueryOptions,
  Placement,
  TabId,
  TabShows,
  Workspace,
} from "./workspaceTypes";
