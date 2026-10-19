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
