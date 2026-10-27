/**
 * The workspace owner's public module (web-app.md WA-10). Features import from here only;
 * everything else in `shell/workspace/` is private.
 */
export { usePaneSidebar, type PaneSidebar } from "./paneSidebar";
export { usePaneQuery, usePaneRedirect, useWorkspace } from "./useWorkspace";
export { setSidebarLayout, SIDEBAR_LAYOUTS, useSidebarLayout, type SidebarLayout } from "./sidebarLayoutPreference";
export { isLayoutOnlyChange } from "./workspaceAddress";
export type { AppPath, OpenOptions, PaneId, PaneQuery, PaneQueryOptions, Placement, SplitCommands, Workspace } from "./workspaceTypes";
