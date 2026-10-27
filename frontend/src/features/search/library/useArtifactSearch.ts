import { useCallback, useMemo, useState } from "react";
import { LIBRARY_SEARCH_LIMIT, searchLibrary, type LibrarySearchItem } from "../../../api/content/searchApi";
import { useQueryAfterTypingPause } from "../../../shared/loading/afterTypingPause";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";

/** What the artifacts tab shows: its own list while nothing narrows it, else the found artifacts. */
export type ArtifactResults = { readonly status: "unfiltered" } | LoadState<readonly LibrarySearchItem[]>;

export interface ArtifactSearch {
  readonly query: string;
  readonly setQuery: (query: string) => void;
  /** The chosen content type; `null` for all types. */
  readonly contentType: string | null;
  readonly setContentType: (contentType: string | null) => void;
  /** The content types among the library's first `LIBRARY_SEARCH_LIMIT` artifacts at `main`, sorted. */
  readonly contentTypes: readonly string[];
  readonly results: ArtifactResults;
  readonly reload: () => void;
}

const NOTHING: Promise<null> = Promise.resolve(null);

/**
 * The library's artifact search (F38): DMW's search syntax over names, descriptions and
 * content, and a filter by content type. Both read `main` only, so the user's proposed
 * artifacts appear only in the unfiltered list. `enabled` is false outside the artifacts tab.
 */
export function useArtifactSearch(projectId: string, enabled: boolean): ArtifactSearch {
  const [query, setQuery] = useState("");
  const [contentType, setContentType] = useState<string | null>(null);
  const searched = useQueryAfterTypingPause(query);
  const listing = useLoad(useCallback(
    (signal: AbortSignal) => enabled ? searchLibrary(projectId, { query: "", kinds: ["artifact"], contentTypes: [], limit: LIBRARY_SEARCH_LIMIT }, signal) : NOTHING,
    [projectId, enabled],
  ));
  const filtering = searched !== "" || contentType !== null;
  const found = useLoad(useCallback(
    (signal: AbortSignal) => enabled && filtering
      ? searchLibrary(projectId, { query: searched, kinds: ["artifact"], contentTypes: contentType === null ? [] : [contentType], limit: LIBRARY_SEARCH_LIMIT }, signal)
      : NOTHING,
    [projectId, enabled, filtering, searched, contentType],
  ));
  const listed = listing.state.status === "loaded" ? listing.state.value : null;
  const contentTypes = useMemo(
    () => [...new Set((listed ?? []).flatMap((item) => item.contentType === null ? [] : [item.contentType]))].sort(),
    [listed],
  );
  const results: ArtifactResults = !filtering ? { status: "unfiltered" }
    : found.state.status !== "loaded" ? found.state : { status: "loaded", value: found.state.value ?? [] };
  return { query, setQuery, contentType, setContentType, contentTypes, results, reload: found.reload };
}

