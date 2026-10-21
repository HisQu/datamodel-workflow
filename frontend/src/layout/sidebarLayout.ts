import { useStoredOpen } from "../ui/layout/useStoredOpen";

/** The sidebar, the top bar offset and the main area offset share one width (UX-3). */
export const SIDEBAR_WIDTH_CLASS = {
  sidebar: "w-[240px]",
  topBarOffset: "left-[240px]",
  mainOffset: "ml-[240px]",
} as const;

/** Open on the first visit (UX-3); afterwards as the user left it. */
export function useSidebarOpen(): readonly [boolean, (open: boolean) => void] {
  return useStoredOpen("dmw.sidebarOpen", true);
}
