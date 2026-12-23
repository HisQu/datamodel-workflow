import { createContext } from "react";
import type { WorkspaceController } from "./workspaceController";
import type { Workspace } from "./workspaceTypes";

/** Private to `shell/workspace/`: features use `useWorkspace()`. Each tab provides its own; the window's chrome gets the active tab's. */
export const WorkspaceContext = createContext<Workspace | null>(null);

/** Private to `shell/workspace/`: the owner's recently closed tabs, for its own new-tab page; each tab provides it. */
export const WorkspaceControllerContext = createContext<Pick<
  WorkspaceController,
  "subscribe" | "getSnapshot" | "reopenClosed"
> | null>(null);
