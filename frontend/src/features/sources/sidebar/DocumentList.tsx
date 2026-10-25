import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../../shared/routing/appPaths";
import type { SourceDocumentSummary } from "../../../api/content/sourcesApi";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";

interface DocumentListProps {
  documents: readonly SourceDocumentSummary[];
  selectedDocumentId: string | null;
  hasMore: boolean;
  loadingMore: boolean;
  onLoadMore: () => void;
}

/**
 * One list of documents (UX-2): no split by processing stage, no delete actions (UX-12).
 * Each links to the exact version listed, so the link opens the same text later (NFR-16).
 */
export default function DocumentList({
  documents,
  selectedDocumentId,
  hasMore,
  loadingMore,
  onLoadMore,
}: DocumentListProps) {
  const { t } = useTranslation();

  if (documents.length === 0) {
    return <p className="app-text-muted px-2 py-3 text-xs">{t("sources.list.empty")}</p>;
  }

  return (
    <>
      <ul className="space-y-1">
        {documents.map((document) => (
          <li key={document.ref.documentId}>
            <Link
              to={appPaths.sourceDocument(document.ref)}
              className={classNames(
                "app-nav-item flex items-center justify-between gap-2 px-3 py-2 text-sm font-semibold",
                document.ref.documentId === selectedDocumentId && "app-nav-item-active",
              )}
              aria-current={document.ref.documentId === selectedDocumentId ? "page" : undefined}
              title={document.ref.documentId}
            >
              <span className="truncate">{document.key}</span>
            </Link>
          </li>
        ))}
      </ul>
      {hasMore ? (
        <AppButton
          type="button"
          variant="secondary"
          size="sm"
          fullWidth={true}
          className="mt-3"
          disabled={loadingMore}
          onClick={onLoadMore}
        >
          {loadingMore ? t("common.loading") : t("sources.list.loadMore")}
        </AppButton>
      ) : null}
    </>
  );
}
