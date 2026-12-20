import { useSyncExternalStore } from "react";
import { setStoredString, useStoredString } from "../../../shared/storage/storedString";

/**
 * The person's own choice to keep a Run's message box collapsed, for more room for the Run (Johannes, 30 Nov 10:20): a
 * convenience of this browser, kept in local storage. Without storage the box starts open, and a choice holds for the
 * page only.
 */
const STORAGE_KEY = "dmw.run.composerCollapsed";
const COLLAPSED = "collapsed";

/**
 * Each collapse by the person in this window, counted, so every open Run closes its box at once, also when the stored
 * choice already was "collapsed" and a Run had it open for an ask or a correction.
 */
let collapses = 0;
const readers = new Set<() => void>();

function subscribe(reader: () => void): () => void {
  readers.add(reader);
  return () => {
    readers.delete(reader);
  };
}

export interface ComposerChoice {
  readonly keptCollapsed: boolean;
  /** How many times the person collapsed a box in this window; a new one closes every Run's box. */
  readonly collapses: number;
}

export function useComposerChoice(): ComposerChoice {
  const keptCollapsed = useStoredString(STORAGE_KEY) === COLLAPSED;
  return {
    keptCollapsed,
    collapses: useSyncExternalStore(
      subscribe,
      () => collapses,
      () => 0,
    ),
  };
}

export function keepComposerCollapsed(): void {
  collapses += 1;
  setStoredString(STORAGE_KEY, COLLAPSED);
  for (const reader of readers) reader();
}

export function keepComposerOpen(): void {
  setStoredString(STORAGE_KEY, null);
}
