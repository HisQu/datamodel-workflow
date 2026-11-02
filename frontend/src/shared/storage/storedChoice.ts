import { useSyncExternalStore } from "react";
import { readStoredString, writeStoredString } from "./storedString";

/** A view choice kept in local storage that every view using it follows at once, also in another window. */
export interface StoredChoice<T extends string> {
  readonly get: () => T;
  readonly set: (value: T) => void;
  /** The choice now; a component re-renders when it changes. */
  readonly use: () => T;
}

/**
 * One of `choices`, kept under `storageKey`; anything else stored, or nothing, is `fallback`.
 * Views in this window follow `set` at once, views in other windows follow the storage event.
 */
export function storedChoice<const T extends string>(storageKey: string, choices: readonly T[], fallback: T): StoredChoice<T> {
  const listeners = new Set<() => void>();
  const get = (): T => choices.find((choice) => choice === readStoredString(storageKey)) ?? fallback;
  const set = (value: T) => {
    writeStoredString(storageKey, value);
    for (const listener of listeners) listener();
  };
  const subscribe = (listener: () => void) => {
    listeners.add(listener);
    const onStorage = (event: StorageEvent) => { if (event.key === storageKey || event.key === null) listener(); };
    window.addEventListener("storage", onStorage);
    return () => { listeners.delete(listener); window.removeEventListener("storage", onStorage); };
  };
  return { get, set, use: () => useSyncExternalStore(subscribe, get, () => fallback) };
}
