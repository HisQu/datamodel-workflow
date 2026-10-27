import { createContext, useContext } from "react";

/** The calling pane's sidebar, which the pane's layout owns (WA-10): a page may ask to open it, never lay it out. */
export interface PaneSidebar {
  readonly isOpen: boolean;
  readonly open: () => void;
}

export const PaneSidebarContext = createContext<PaneSidebar | null>(null);

/** The sidebar of the pane the calling page renders in; `null` outside a pane's layout. */
export function usePaneSidebar(): PaneSidebar | null {
  return useContext(PaneSidebarContext);
}
