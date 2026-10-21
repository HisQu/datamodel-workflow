import { useSyncExternalStore } from "react";
import { readStoredString, writeStoredString } from "../../../shared/storage/storedString";

export type ToolCallDisplay = "hidden" | "condensed" | "detailed";
export const TOOL_CALL_DISPLAYS: readonly ToolCallDisplay[] = ["hidden", "condensed", "detailed"];
export const TOOL_CALL_DISPLAY_STORAGE_KEY = "dmw.toolCallDisplay";
export const DEFAULT_TOOL_CALL_DISPLAY: ToolCallDisplay = "condensed";

/** Local view preference; unknown values use the condensed default (web-app.md WA-4). */
export function parseToolCallDisplay(value: string | null): ToolCallDisplay {
  return value === "hidden" || value === "detailed" || value === "condensed" ? value : DEFAULT_TOOL_CALL_DISPLAY;
}

let profileDisplay: ToolCallDisplay | undefined;
const overrides = new Map<string, ToolCallDisplay>();
const listeners = new Set<() => void>();
const notify = () => { for (const listener of listeners) listener(); };

export function getToolCallDisplay(threadId?: string): ToolCallDisplay {
  return (threadId === undefined ? undefined : overrides.get(threadId)) ?? profileDisplay ?? parseToolCallDisplay(readStoredString(TOOL_CALL_DISPLAY_STORAGE_KEY));
}

export function setToolCallDisplay(display: ToolCallDisplay, threadId?: string): void {
  if (threadId === undefined) {
    profileDisplay = display;
    writeStoredString(TOOL_CALL_DISPLAY_STORAGE_KEY, display);
  } else {
    overrides.set(threadId, display);
  }
  notify();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  const onStorage = (event: StorageEvent) => {
    if (event.key === TOOL_CALL_DISPLAY_STORAGE_KEY || event.key === null) {
      profileDisplay = undefined;
      notify();
    }
  };
  window.addEventListener("storage", onStorage);
  return () => { listeners.delete(listener); window.removeEventListener("storage", onStorage); };
}

/** All Thread views update together; a Thread override lasts only for this page. */
export function useToolCallDisplay(threadId?: string): ToolCallDisplay {
  return useSyncExternalStore(subscribe, () => getToolCallDisplay(threadId), () => DEFAULT_TOOL_CALL_DISPLAY);
}
