import { useCallback, useState } from "react";
import {
  listSourceDocuments,
  type SourceDocumentListPage,
  type SourceDocumentSummary,
} from "../../../api/content/sourcesApi";
import { reportUiError, toUiError, type UiError } from "../../../errors/uiError";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";
import type { CollectionVersionRef } from "../../../shared/references/contentReferences";

export interface DocumentListHandle {
  readonly firstPage: LoadState<SourceDocumentListPage>;
  readonly documents: readonly SourceDocumentSummary[];
  readonly totalDocumentCount: number;
  readonly hasMore: boolean;
  readonly loadingMore: boolean;
  readonly loadMoreError: UiError | null;
  readonly loadMore: () => void;
  readonly reload: () => void;
}

const PAGE_SIZE = 100;

/** The documents of one corpus version, a page at a time ("Load more"), in creation order. */
export function useDocumentList(corpusVersion: CollectionVersionRef): DocumentListHandle {
  const { collectionId, commit } = corpusVersion;
  const loadFirstPage = useCallback(
    (signal: AbortSignal) =>
      listSourceDocuments({ corpusVersion: { collectionId, commit }, offset: 0, limit: PAGE_SIZE }, signal),
    [collectionId, commit],
  );
  const { state: firstPage, reload: reloadFirstPage } = useLoad(loadFirstPage);
  const [furtherPages, setFurtherPages] = useState<{ readonly commit: string; readonly documents: readonly SourceDocumentSummary[] } | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState<UiError | null>(null);

  // Pages loaded for an older version of the corpus do not belong to this list.
  const laterDocuments = furtherPages?.commit === commit ? furtherPages.documents : [];
  const documents = firstPage.status === "loaded" ? [...firstPage.value.documents, ...laterDocuments] : [];
  const totalDocumentCount = firstPage.status === "loaded" ? firstPage.value.totalDocumentCount : 0;
  const hasMore = documents.length < totalDocumentCount;

  const loadMore = useCallback(() => {
    if (!hasMore || loadingMore) {
      return;
    }
    setLoadingMore(true);
    setLoadMoreError(null);
    listSourceDocuments({ corpusVersion: { collectionId, commit }, offset: documents.length, limit: PAGE_SIZE }).then(
      (page) => {
        setFurtherPages((previous) => ({
          commit,
          documents: [...(previous?.commit === commit ? previous.documents : []), ...page.documents],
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
  }, [collectionId, commit, documents.length, hasMore, loadingMore]);

  const reload = useCallback(() => {
    setFurtherPages(null);
    setLoadMoreError(null);
    reloadFirstPage();
  }, [reloadFirstPage]);

  return { firstPage, documents, totalDocumentCount, hasMore, loadingMore, loadMoreError, loadMore, reload };
}
