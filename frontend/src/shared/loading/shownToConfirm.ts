import { createContext, useCallback, useContext, useId, useLayoutEffect, useState } from "react";

/** How much of what a person confirms is on screen: all of it, still loading, or failed to load. */
export type ShownState = "shown" | "loading" | "failed";

/** A view's report under its id; `null` when it leaves. */
export type ShownReport = (id: string, state: ShownState | null) => void;

/**
 * Where views a person step embeds report how much of them is shown (the orchestrator, 17 Nov:
 * what a step shows as the thing confirmed must be fully shown before the answer can be sent).
 * None outside a step's answer, such as in the settled log: a report there goes nowhere.
 */
export const ShownReports = createContext<ShownReport | null>(null);

/** Say to the answer this view sits in how far its own load (`useLoad`'s state) has come. Before
 * paint, so no Confirm flashes up. A view that loads nothing reports nothing and is shown at once. */
export function useReportShown(load: { readonly status: "loading" | "loaded" | "failed" }): void {
  const report = useContext(ShownReports);
  const id = useId();
  const state: ShownState = load.status === "loaded" ? "shown" : load.status;
  useLayoutEffect(() => {
    report?.(id, state);
  }, [report, id, state]);
  useLayoutEffect(
    () => () => {
      report?.(id, null);
    },
    [report, id],
  );
}

/** The answer's side: failed if any embedded view failed, loading if any loads, else shown; with nothing embedded, shown. */
export function useShownReports(): { readonly shown: ShownState; readonly report: ShownReport } {
  const [states, setStates] = useState<ReadonlyMap<string, ShownState>>(() => new Map());
  const report = useCallback<ShownReport>((id, state) => {
    setStates((previous) => {
      if ((previous.get(id) ?? null) === state) return previous;
      const next = new Map(previous);
      if (state === null) next.delete(id);
      else next.set(id, state);
      return next;
    });
  }, []);
  const values = [...states.values()];
  const shown = values.includes("failed") ? "failed" : values.includes("loading") ? "loading" : "shown";
  return { shown, report };
}
