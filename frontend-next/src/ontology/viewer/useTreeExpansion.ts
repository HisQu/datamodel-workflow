import { useCallback, useEffect, useRef, useState } from "react";
import type { Dispatch, SetStateAction } from "react";

const EMPTY_KEYS: readonly string[] = [];

function loadExpanded(storageKey: string, fallback: readonly string[]): Set<string> {
  try {
    const saved = window.localStorage.getItem(storageKey);
    const parsed: unknown = saved ? JSON.parse(saved) : null;
    if (Array.isArray(parsed) && parsed.every((key) => typeof key === "string")) {
      return new Set(parsed);
    }
  } catch {
    // Local storage is a convenience only.
  }
  return new Set(fallback);
}

export function useTreeExpansion(
  storageKey: string,
  fallback: readonly string[] = EMPTY_KEYS
): [Set<string>, Dispatch<SetStateAction<Set<string>>>, (key: string) => void] {
  const [expanded, setExpanded] = useState(() => loadExpanded(storageKey, fallback));
  const currentStorageKey = useRef(storageKey);

  useEffect(() => {
    if (currentStorageKey.current !== storageKey) {
      currentStorageKey.current = storageKey;
      setExpanded(loadExpanded(storageKey, fallback));
      return;
    }
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(Array.from(expanded)));
    } catch {
      // Local storage is a convenience only.
    }
  }, [expanded, fallback, storageKey]);

  const toggle = useCallback((key: string) => {
    setExpanded((previous) => {
      const next = new Set(previous);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }, []);

  return [expanded, setExpanded, toggle];
}

