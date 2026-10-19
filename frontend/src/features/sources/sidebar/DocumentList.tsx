import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { appPaths } from "../../../app/appPaths";
import type { SourceDocumentSummary } from "../../../api/sourcesApi";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";

interface DocumentListProps {
  documents: readonly SourceDocumentSummary[];
  selectedDocumentId: string | null;
  hasMore: boolean;
  loadingMore: boolean;
  onLoadMore: () => void;
}

/** One list of documents (UX-2): no split by processing stage, no delete actions (UX-12). */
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
          <li key={document.documentId}>
            <Link
              to={appPaths.sourceDocument({ documentId: document.documentId, version: null })}
              className={classNames(
                "app-nav-item flex items-center justify-between gap-2 px-3 py-2 text-sm font-semibold",
                document.documentId === selectedDocumentId && "app-nav-item-active",
              )}
              aria-current={document.documentId === selectedDocumentId ? "page" : undefined}
            >
              <span className="truncate">{document.documentId}</span>
              <span className="app-chip shrink-0 px-2 text-xs font-normal">
                {t("sources.list.versionCount", { count: document.versionCount })}
              </span>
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
