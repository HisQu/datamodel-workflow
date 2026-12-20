import { createContext, useContext, useEffect, useState, type Dispatch, type SetStateAction } from "react";
import { useLocation } from "react-router";

/**
 * What the person filled in at each step of one tab's history, kept for the tab's life (`TabHost`), so
 * Back shows a form as they left it, as a browser's Back does (Johannes, 25 Nov 15:16: "you go 'back' in a
 * tab and you don't get to the prefilled already clicked through options"). A step is the tab's address: the
 * window's Back moves the tab's router to it anew (`WorkspaceController.followWindow`), so no router entry
 * outlives it, and a preparation's address names its request, so a new one starts fresh. The oldest values go
 * first past the limit.
 */
export class EntryValues {
  private readonly values = new Map<string, unknown>();

  constructor(private readonly limit: number) {}

  read(entry: string, name: string): { readonly value: unknown } | undefined {
    const key = `${entry}\u0000${name}`;
    return this.values.has(key) ? { value: this.values.get(key) } : undefined;
  }

  keep(entry: string, name: string, value: unknown): void {
    const key = `${entry}\u0000${name}`;
    this.values.delete(key);
    this.values.set(key, value);
    const oldest = this.values.size > this.limit ? this.values.keys().next().value : undefined;
    if (oldest !== undefined) this.values.delete(oldest);
  }
}

export const EntryValuesContext = createContext<EntryValues | null>(null);
const VALUES_PER_TAB = 200;
export const newEntryValues = () => new EntryValues(VALUES_PER_TAB);

/**
 * `useState` for what a person fills in or chooses on a page: Back to this step of the tab's history
 * starts it with what it held when they left. `name` is unique on its page. Outside a tab it is `useState`.
 */
export function useEntryState<T>(name: string, initial: T | (() => T)): readonly [T, Dispatch<SetStateAction<T>>] {
  const values = useContext(EntryValuesContext);
  const { pathname, search } = useLocation();
  const entry = pathname + search;
  const [value, setValue] = useState<T>(() => {
    const kept = values?.read(entry, name);
    if (kept !== undefined) return kept.value as T;
    return typeof initial === "function" ? (initial as () => T)() : initial;
  });
  useEffect(() => {
    values?.keep(entry, name, value);
  }, [values, entry, name, value]);
  return [value, setValue] as const;
}
