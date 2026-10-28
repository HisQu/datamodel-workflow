import { useCallback, useSyncExternalStore } from "react";
import { sameChatReference, type ChatReference } from "./chatReference";

/**
 * The references a person sent to the chat and hasn't sent to the agent yet (F96), per
 * project. Selecting in one pane fills the composer in the other, as selecting text in T3
 * fills its message box; a reference picked before any Thread is open waits for the next
 * composer. Kept for this browser tab only: both panes of the split share it (the second
 * is a same-origin frame of the tab), another tab doesn't. The composer owns emptying it.
 */
const KEY_PREFIX = "dmw.chat.references.";
/** Same-window changes; the `storage` event brings the other pane's. */
const CHANGED = "dmw.chat.references.changed";
const NONE: readonly ChatReference[] = [];

/** The last read per project, so an unchanged tray keeps its identity between renders. */
const lastRead = new Map<string, { readonly raw: string | null; readonly references: readonly ChatReference[] }>();

function readTray(projectId: string): readonly ChatReference[] {
  let raw: string | null;
  try {
    raw = window.sessionStorage.getItem(KEY_PREFIX + projectId);
  } catch {
    return NONE;
  }
  const cached = lastRead.get(projectId);
  if (cached?.raw === raw) return cached.references;
  const references = raw === null ? NONE : parseTray(raw);
  lastRead.set(projectId, { raw, references });
  return references;
}

function parseTray(raw: string): readonly ChatReference[] {
  try {
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter(isChatReference) : NONE;
  } catch {
    return NONE;
  }
}

function isChatReference(value: unknown): value is ChatReference {
  if (typeof value !== "object" || value === null) return false;
  const { reference, name, quote } = value as Partial<Record<keyof ChatReference, unknown>>;
  return typeof reference === "string" && reference !== "" && typeof name === "string" && (quote === null || typeof quote === "string");
}

function writeTray(projectId: string, references: readonly ChatReference[]): void {
  try {
    if (references.length === 0) {
      window.sessionStorage.removeItem(KEY_PREFIX + projectId);
    } else {
      window.sessionStorage.setItem(KEY_PREFIX + projectId, JSON.stringify(references));
    }
  } catch {
    // Storage blocked: nothing reaches the chat, as with no composer at all.
  }
  window.dispatchEvent(new Event(CHANGED));
}

/** Add `reference` to the project's chat; one already there stays once. */
export function sendToChat(projectId: string, reference: ChatReference): void {
  const current = readTray(projectId);
  if (current.some((kept) => sameChatReference(kept, reference))) return;
  writeTray(projectId, [...current, reference]);
}

export function removeFromChat(projectId: string, reference: ChatReference): void {
  writeTray(projectId, readTray(projectId).filter((kept) => !sameChatReference(kept, reference)));
}

/** After a send: the references it carried leave the tray; ones added meanwhile stay. */
export function takeFromChat(projectId: string, sent: readonly ChatReference[]): void {
  writeTray(projectId, readTray(projectId).filter((kept) => !sent.some((gone) => sameChatReference(gone, kept))));
}

function subscribe(listener: () => void): () => void {
  window.addEventListener(CHANGED, listener);
  window.addEventListener("storage", listener);
  return () => {
    window.removeEventListener(CHANGED, listener);
    window.removeEventListener("storage", listener);
  };
}

/** The project's references waiting for the chat, in the order they were sent. */
export function useChatReferences(projectId: string | null): readonly ChatReference[] {
  const snapshot = useCallback(() => (projectId === null ? NONE : readTray(projectId)), [projectId]);
  return useSyncExternalStore(subscribe, snapshot);
}
