import { useEffect, useState } from "react";
import { readStoredString, writeStoredString } from "../../shared/storage/storedString";

export interface SizeBounds {
  /** Nothing stored yet, or nothing readable: this. */
  readonly initial: number;
  readonly min: number;
  readonly max: number;
}

function readSize(storageKey: string, { initial, min, max }: SizeBounds): number {
  const text = readStoredString(storageKey)?.trim() ?? "";
  const stored = text === "" ? Number.NaN : Number(text);
  return Number.isFinite(stored) ? Math.min(max, Math.max(min, stored)) : initial;
}

/**
 * A size the user sets by a resize handle, such as a sidebar's width (F138), kept in local
 * storage under `storageKey` so it stays as they left it, within its bounds. A new key or new
 * bounds read it again.
 */
export function useStoredSize(storageKey: string, bounds: SizeBounds): readonly [number, (size: number) => void] {
  const [size, setSize] = useState(() => readSize(storageKey, bounds));
  const inputs = `${storageKey}|${String(bounds.initial)}|${String(bounds.min)}|${String(bounds.max)}`;
  const [readFor, setReadFor] = useState(inputs);
  if (readFor !== inputs) {
    setReadFor(inputs);
    setSize(readSize(storageKey, bounds));
  }
  useEffect(() => { writeStoredString(storageKey, String(size)); }, [storageKey, size]);
  return [size, setSize] as const;
}
