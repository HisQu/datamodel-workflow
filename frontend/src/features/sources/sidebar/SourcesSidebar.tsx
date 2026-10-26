import { ArrowUpTrayIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { Link, useMatch } from "react-router";
import type { CorpusSummary } from "../../../api/content/corporaApi";
import { appPaths, ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { parseDocumentAddress } from "../../../shared/references/contentReferences";
import { buttonClassName } from "../../../ui/styles/buttonStyles";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_SECTION_TITLE_CLASS } from "../../../ui/styles/formStyles";
import { useCorpusSelection } from "../corpus/corpusSelectionContext";
import CorpusSelector from "../corpus/CorpusSelector";
import DocumentList from "./DocumentList";
import DocumentNavigationControls from "./DocumentNavigationControls";
import OpenDocumentForm from "./OpenDocumentForm";
import { useDocumentList } from "./useDocumentList";
import { useDocumentNavigation } from "./useDocumentNavigation";
import LoadStatus from "../../../ui/feedback/LoadStatus";

/** The Sources section's sidebar: the corpus, browsing, opening by reference, and the document list. */
export default function SourcesSidebar() {
  const { t } = useTranslation();
  const projects = useProjects();
  const { corpora, selectedCorpus, reloadCorpora } = useCorpusSelection();
  const mayImport = chosenProjectPermits(projects, "propose_change");

  return (
    <div className="space-y-4 px-3 py-4">
      <OpenDocumentForm />
      {projects.selectedProjectId === null ? (
        <p className="app-text-muted px-1 text-xs">
          <Link to={appPaths.projects()} className="app-link underline">{t("sources.sidebar.chooseProject")}</Link>
        </p>
      ) : null}
      {corpora === null ? null : <LoadStatus state={corpora} loadingLabel={t("common.loading")} onRetry={reloadCorpora} compact />}
      {corpora?.status === "loaded" && selectedCorpus === null ? (
        <p className="app-text-muted px-1 text-xs">{t("sources.sidebar.noCorpus")}</p>
      ) : null}
      {mayImport && projects.selectedProjectId !== null ? (
        <Link to={appPaths.sourcesImport()} className={classNames(buttonClassName("secondary", "sm"), "w-full justify-center gap-2")}>
          <ArrowUpTrayIcon className="h-4 w-4" aria-hidden="true" />
          {t("sources.import.button")}
        </Link>
      ) : null}
      {selectedCorpus === null ? null : (
        <>
          <CorpusSelector />
          <CorpusDocuments key={`${selectedCorpus.corpusId}@${selectedCorpus.latestVersion.commit}`} corpus={selectedCorpus} />
        </>
      )}
    </div>
  );
}

function CorpusDocuments({ corpus }: { corpus: CorpusSummary }) {
  const { t } = useTranslation();
  const documentMatch = useMatch(ROUTE_PATTERNS.sourceDocument);
  const selectedDocumentId = parseDocumentAddress(documentMatch?.params.documentAddress)?.documentId ?? null;
  const list = useDocumentList(corpus.latestVersion);
  const navigation = useDocumentNavigation(corpus.latestVersion, list.totalDocumentCount, list.documents, selectedDocumentId);
  const listAvailable = list.firstPage.status === "loaded";

  return (
    <>
      <div className="space-y-2">
        <DocumentNavigationControls navigation={navigation} enabled={listAvailable && list.totalDocumentCount > 0} />
        {navigation.navigationError ? <ErrorNotice error={navigation.navigationError} compact={true} /> : null}
      </div>
      <nav aria-label={t("sources.list.title")}>
        <p className={`${FORM_SECTION_TITLE_CLASS} mb-2 px-1 text-[11px]`}>
          {t("sources.list.titleWithCount", { count: list.totalDocumentCount })}
        </p>
        <LoadStatus state={list.firstPage} loadingLabel={t("common.loading")} onRetry={list.reload} compact />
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
    </>
  );
}
