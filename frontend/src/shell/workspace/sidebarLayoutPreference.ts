import { useSyncExternalStore } from "react";
import { readStoredString, writeStoredString } from "../../shared/storage/storedString";

/**
 * Profile › Personal preferences › sidebar layout (F34; WA-10; interpretation I-6): in split
 * view, a sidebar in each pane, or only in the pane last worked in. Kept in this browser,
 * like the language and the theme: the account's settings on the server don't hold it yet.
 */
export type SidebarLayout = "eachPane" | "activePane";

export const SIDEBAR_LAYOUTS: readonly SidebarLayout[] = ["eachPane", "activePane"];

const STORAGE_KEY = "dmw.sidebarLayout";

function readSidebarLayout(): SidebarLayout {
  return readStoredString(STORAGE_KEY) === "activePane" ? "activePane" : "eachPane";
}

const listeners = new Set<() => void>();

export function setSidebarLayout(layout: SidebarLayout): void {
  writeStoredString(STORAGE_KEY, layout);
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  const onStorage = (event: StorageEvent) => {
    if (event.key === STORAGE_KEY || event.key === null) listener();
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

export function useSidebarLayout(): SidebarLayout {
  return useSyncExternalStore(subscribe, readSidebarLayout, () => "eachPane");
}
