import { useCallback, useState } from "react";
import {
  listSourceDocuments,
  type SourceDocumentListPage,
  type SourceDocumentSummary,
} from "../../../api/sourcesApi";
import { reportUiError, toUiError, type UiError } from "../../../errors/uiError";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";

export interface DocumentListHandle {
  readonly firstPage: LoadState<SourceDocumentListPage>;
  readonly documents: readonly SourceDocumentSummary[];
  readonly hasMore: boolean;
  readonly loadingMore: boolean;
  readonly loadMoreError: UiError | null;
  readonly loadMore: () => void;
  readonly reload: () => void;
}

interface FurtherPages {
  readonly documents: readonly SourceDocumentSummary[];
  readonly nextPageCursor: string | null;
}

/** The project's documents, a page at a time ("Load more"). */
export function useDocumentList(): DocumentListHandle {
  const loadFirstPage = useCallback(
    (signal: AbortSignal) => listSourceDocuments({ cursor: null }, signal),
    [],
  );
  const { state: firstPage, reload: reloadFirstPage } = useLoad(loadFirstPage);
  const [furtherPages, setFurtherPages] = useState<FurtherPages | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState<UiError | null>(null);

  const firstDocuments = firstPage.status === "loaded" ? firstPage.value.documents : [];
  const nextPageCursor =
    furtherPages?.nextPageCursor ??
    (furtherPages === null && firstPage.status === "loaded" ? firstPage.value.nextPageCursor : null);

  const loadMore = useCallback(() => {
    if (nextPageCursor === null || loadingMore) {
      return;
    }
    setLoadingMore(true);
    setLoadMoreError(null);
    listSourceDocuments({ cursor: nextPageCursor }).then(
      (page) => {
        setFurtherPages((previous) => ({
          documents: [...(previous?.documents ?? []), ...page.documents],
          nextPageCursor: page.nextPageCursor,
        }));
        setLoadingMore(false);
      },
      (caught: unknown) => {
        const error = toUiError(caught);
        reportUiError(error);
        setLoadMoreError(error);
        setLoadingMore(false);
      },
    );
  }, [loadingMore, nextPageCursor]);

  const reload = useCallback(() => {
    setFurtherPages(null);
    setLoadMoreError(null);
    reloadFirstPage();
  }, [reloadFirstPage]);

  return {
    firstPage,
    documents: [...firstDocuments, ...(furtherPages?.documents ?? [])],
    hasMore: nextPageCursor !== null,
    loadingMore,
    loadMoreError,
    loadMore,
    reload,
  };
}
