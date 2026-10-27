import { createContext } from "react";
import type { AppPath, Workspace } from "./workspaceTypes";

/** What the owner gives each pane: the workspace, and how a pane's own path becomes the full address. */
export interface WorkspaceBinding {
  readonly workspace: Workspace;
  /** The address for `panePath` in this pane, with the layout kept: the main pane adds `split`; the side pane adds nothing. */
  readonly addressOf: (panePath: AppPath) => string;
}

/** Private to `shell/workspace/`: features use `useWorkspace()` and `usePaneQuery()`. */
export const WorkspaceContext = createContext<WorkspaceBinding | null>(null);
