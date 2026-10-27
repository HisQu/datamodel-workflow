import { useStoredOpen } from "../ui/layout/useStoredOpen";

/** The sidebar's one width (UX-3); it sits in its pane, under the top bar (WA-10). */
export const SIDEBAR_WIDTH_CLASS = "w-[240px]";

/**
 * Open on the first visit (UX-3); afterwards as the user left it. The split view's second
 * pane keeps its own, closed at first: it is narrow.
 */
export function useSidebarOpen(inSidePane: boolean): readonly [boolean, (open: boolean) => void] {
  return useStoredOpen(inSidePane ? "dmw.sidePage.sidebarOpen" : "dmw.sidebarOpen", !inSidePane);
}
