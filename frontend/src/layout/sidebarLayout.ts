import { useEffect, useState } from "react";

/** The sidebar, the top bar offset and the main area offset share one width (UX-3). */
export const SIDEBAR_WIDTH_CLASS = {
  sidebar: "w-[240px]",
  topBarOffset: "left-[240px]",
  mainOffset: "ml-[240px]",
} as const;

const SIDEBAR_OPEN_STORAGE_KEY = "dmw.sidebarOpen";

/** Open on the first visit (UX-3); afterwards as the user left it. */
export function useSidebarOpen(): readonly [boolean, (open: boolean) => void] {
  const [open, setOpen] = useState(() => localStorage.getItem(SIDEBAR_OPEN_STORAGE_KEY) !== "false");

  useEffect(() => {
    localStorage.setItem(SIDEBAR_OPEN_STORAGE_KEY, String(open));
  }, [open]);

  return [open, setOpen] as const;
}
