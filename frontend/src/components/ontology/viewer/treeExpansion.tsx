import React, { useCallback, useEffect, useRef, useState } from "react";
import type { Dispatch, SetStateAction } from "react";
import { ChevronDownIcon, ChevronRightIcon } from "@heroicons/react/20/solid";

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

interface TreeExpandToggleProps {
  expanded: boolean;
  label: string;
  onClick: () => void;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export function TreeExpandToggle({ expanded, label, onClick, t }: TreeExpandToggleProps) {
  return <button type="button" className="app-button app-button-ghost app-button-xs h-6 w-6 p-0"
    onClick={onClick} aria-expanded={expanded}
    aria-label={t(expanded ? "ontologyViewer.collapseEntity" : "ontologyViewer.expandEntity", { name: label })}>
    {expanded ? <ChevronDownIcon className="h-4 w-4" aria-hidden="true" />
      : <ChevronRightIcon className="h-4 w-4" aria-hidden="true" />}
  </button>;
}
