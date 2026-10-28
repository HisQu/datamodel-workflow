import { useStoredOpen } from "../ui/layout/useStoredOpen";

/** The sidebar's one width (UX-3); it sits under the top bar, beside the tabs (WA-10). */
export const SIDEBAR_WIDTH_CLASS = "w-[240px]";

/** Open on the first visit (UX-3); afterwards as the user left it. One sidebar for the window (F90, Q4). */
export function useSidebarOpen(): readonly [boolean, (open: boolean) => void] {
  return useStoredOpen("dmw.sidebarOpen", true);
}
