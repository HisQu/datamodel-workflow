import { isAbortError } from "../../../api/http/httpClient";
import { toUiError, type UiError } from "../../../errors/uiError";
import { searchProcessItems, type ProcessSearchItem, type SearchKind } from "./processSearchApi";

export const SEARCH_DELAY_MILLISECONDS = 400;
export type SimilarSearchState =
  | { readonly status: "loading" }
  | { readonly status: "loaded"; readonly items: readonly ProcessSearchItem[] }
  | { readonly status: "failed"; readonly error: UiError };

export function similarQuery(name: string, description: string): string {
  return `${name} ${description}`.trim().replace(/\s+/g, " ").slice(0, 1000);
}

/** Cancel both the debounce and the request. Guard success too, even if a transport ignores abort. */
export function watchSimilarItems(projectId: string, query: string, kinds: readonly SearchKind[], receive: (state: SimilarSearchState) => void): () => void {
  const controller = new AbortController();
  const timer = globalThis.setTimeout(() => {
    searchProcessItems(projectId, query, kinds, controller.signal).then(
      (items) => { if (!controller.signal.aborted) receive({ status: "loaded", items }); },
      (caught: unknown) => {
        if (!controller.signal.aborted && !isAbortError(caught)) receive({ status: "failed", error: toUiError(caught) });
      },
    );
  }, SEARCH_DELAY_MILLISECONDS);
  return () => { globalThis.clearTimeout(timer); controller.abort(); };
}
