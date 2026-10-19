import { useTranslation } from "react-i18next";
import { useMatch } from "react-router";
import { parseDocumentAddress, ROUTE_PATTERNS } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import { FORM_SECTION_TITLE_CLASS } from "../../../ui/styles/formStyles";
import DocumentList from "./DocumentList";
import DocumentNavigationControls from "./DocumentNavigationControls";
import OpenDocumentForm from "./OpenDocumentForm";
import { useDocumentList } from "./useDocumentList";
import { useDocumentNavigation } from "./useDocumentNavigation";

/** The Sources section's sidebar: browse, open by reference, and the document list. */
export default function SourcesSidebar() {
  const { t } = useTranslation();
  const documentMatch = useMatch(ROUTE_PATTERNS.sourceDocument);
  const selectedDocumentId = parseDocumentAddress(documentMatch?.params.documentAddress)?.documentId ?? null;
  const list = useDocumentList();
  const navigation = useDocumentNavigation(selectedDocumentId);
  const listAvailable = list.firstPage.status === "loaded";

  return (
    <div className="space-y-4 px-3 py-4">
      <div className="space-y-2">
        <DocumentNavigationControls navigation={navigation} enabled={listAvailable} />
        {listAvailable && navigation.navigationError ? (
          <ErrorNotice error={navigation.navigationError} compact={true} />
        ) : null}
        <OpenDocumentForm />
      </div>

      <nav aria-label={t("sources.list.title")}>
        <p className={`${FORM_SECTION_TITLE_CLASS} mb-2 px-1 text-[11px]`}>{t("sources.list.title")}</p>
        {list.firstPage.status === "loading" ? <LoadingIndicator label={t("common.loading")} /> : null}
        {list.firstPage.status === "failed" ? (
          <ErrorNotice error={list.firstPage.error} onRetry={list.reload} compact={true} />
        ) : null}
        {listAvailable ? (
          <DocumentList
            documents={list.documents}
            selectedDocumentId={selectedDocumentId}
            hasMore={list.hasMore}
            loadingMore={list.loadingMore}
            onLoadMore={list.loadMore}
          />
        ) : null}
        {list.loadMoreError ? <ErrorNotice error={list.loadMoreError} onRetry={list.loadMore} compact={true} /> : null}
      </nav>
    </div>
  );
}
