import { useCallback, useSyncExternalStore } from "react";

/**
 * One string kept in local storage, such as the project the user last chose. Local storage
 * is a convenience: unreadable values count as absent, and failed writes are ignored.
 */
export function readStoredString(storageKey: string): string | null {
  try {
    return window.localStorage.getItem(storageKey);
  } catch {
    return null;
  }
}

/** Store `value`, or remove the entry for `null`. */
export function writeStoredString(storageKey: string, value: string | null): void {
  try {
    if (value === null) {
      window.localStorage.removeItem(storageKey);
    } else {
      window.localStorage.setItem(storageKey, value);
    }
  } catch {
    // Storage full or blocked: the choice lives for this page only.
  }
}

/** The views of this window that read each key with `useStoredString`. */
const readers = new Map<string, Set<() => void>>();
/** Each key's latest value in this page, so a choice holds even where storage refuses it. */
const latest = new Map<string, string | null>();

/** Store `value`, as `writeStoredString` does, and tell every view reading `storageKey` here. */
export function setStoredString(storageKey: string, value: string | null): void {
  latest.set(storageKey, value);
  writeStoredString(storageKey, value);
  for (const reader of readers.get(storageKey) ?? []) reader();
}

/**
 * The string stored under `storageKey`, for a choice every view shares, such as a sidebar's width:
 * the view re-renders when `setStoredString` changes it here, or another window changes it.
 */
export function useStoredString(storageKey: string): string | null {
  const subscribe = useCallback((reader: () => void) => {
    const own = readers.get(storageKey) ?? new Set<() => void>();
    readers.set(storageKey, own);
    own.add(reader);
    const onStorage = (event: StorageEvent) => {
      if (event.key !== storageKey && event.key !== null) return;
      latest.delete(storageKey);
      reader();
    };
    window.addEventListener("storage", onStorage);
    return () => { own.delete(reader); window.removeEventListener("storage", onStorage); };
  }, [storageKey]);
  const read = () => (latest.has(storageKey) ? (latest.get(storageKey) ?? null) : readStoredString(storageKey));
  return useSyncExternalStore(subscribe, read, () => null);
}
