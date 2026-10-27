import { ArrowUpTrayIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { Link, useMatch, useNavigate } from "react-router";
import type { CorpusSummary } from "../../../api/content/corporaApi";
import { appPaths, ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useProjects } from "../../../projects/projectContext";
import { formatCollectionVersionRef, parseDocumentAddress } from "../../../shared/references/contentReferences";
import CopyReference from "../../../ui/content/CopyReference";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_SECTION_TITLE_CLASS } from "../../../ui/styles/formStyles";
import { CorpusSearch } from "../../search";
import { useCorpusSelection } from "../corpus/corpusSelectionContext";
import ShownCorporaChoice from "../corpus/ShownCorporaChoice";
import { useImportPreparation } from "../import/useImportPreparation";
import DocumentList from "./DocumentList";
import DocumentNavigationControls from "./DocumentNavigationControls";
import OpenDocumentForm from "./OpenDocumentForm";
import { useDocumentList } from "./useDocumentList";
import { useDocumentNavigation } from "./useDocumentNavigation";
import LoadStatus from "../../../ui/feedback/LoadStatus";

const NO_CORPORA: readonly CorpusSummary[] = [];

/**
 * The Documents sidebar: opening by reference, DMW's one search over the shown corpora, the corpora it
 * lists, and per shown corpus browsing and its document list. Hidden corpora are not loaded (F20).
 */
export default function SourcesSidebar() {
  const { t } = useTranslation();
  const projects = useProjects();
  const { corpora, selectedCorpus, hiddenCorpusIds, reloadCorpora } = useCorpusSelection();
  const loaded = corpora?.status === "loaded" ? corpora.value : NO_CORPORA;
  const shown = loaded.filter((corpus) => !hiddenCorpusIds.has(corpus.corpusId));
  const startImport = useImportPreparation();
  const navigate = useNavigate();

  return (
    <div className="space-y-4 px-3 py-4">
      <OpenDocumentForm />
      {projects.selectedProjectId === null ? (
        <p className="app-text-muted px-1 text-xs">
          <Link to={appPaths.projects()} className="app-link underline">{t("sources.sidebar.chooseProject")}</Link>
        </p>
      ) : null}
      {projects.selectedProjectId === null ? null : (
        <CorpusSearch
          projectId={projects.selectedProjectId}
          corpora={{ list: loaded, excluded: hiddenCorpusIds }}
          onSelectHit={(hit) => { void navigate(appPaths.sourceDocument(hit.document, hit.segmentPath)); }}
        />
      )}
      {corpora === null ? null : <LoadStatus state={corpora} loadingLabel={t("common.loading")} onRetry={reloadCorpora} compact />}
      {corpora?.status === "loaded" && selectedCorpus === null ? (
        <p className="app-text-muted px-1 text-xs">{t("sources.sidebar.noCorpus")}</p>
      ) : null}
      {startImport === null ? null : (
        <AppButton variant="secondary" size="sm" fullWidth className="gap-2" onClick={startImport}>
          <ArrowUpTrayIcon className="h-4 w-4" aria-hidden="true" />
          {t("sources.import.button")}
        </AppButton>
      )}
      <ShownCorporaChoice corpora={loaded} />
      {loaded.length > 0 && shown.length === 0 ? <p className="app-text-muted px-1 text-xs">{t("sources.corpus.allHidden")}</p> : null}
      {shown.map((corpus) => (
        <CorpusDocuments key={`${corpus.corpusId}@${corpus.latestVersion.commit}`} corpus={corpus} />
      ))}
    </div>
  );
}

/** One corpus's documents; using them makes it the corpus worked in. */
function CorpusDocuments({ corpus }: { corpus: CorpusSummary }) {
  const { t } = useTranslation();
  const { selectCorpus } = useCorpusSelection();
  const documentMatch = useMatch(ROUTE_PATTERNS.sourceDocument);
  const selectedDocumentId = parseDocumentAddress(documentMatch?.params.documentAddress)?.documentId ?? null;
  const list = useDocumentList(corpus.latestVersion);
  const navigation = useDocumentNavigation(corpus.latestVersion, list.totalDocumentCount, list.documents, selectedDocumentId);
  const listAvailable = list.firstPage.status === "loaded";

  return (
    <section className="space-y-4" aria-label={corpus.name} onClickCapture={() => { selectCorpus(corpus.corpusId); }}>
      <div className="space-y-1">
        <p className="app-title px-1 text-sm font-semibold">{corpus.name}</p>
        <p className="app-text-muted flex items-center gap-1 px-1 text-xs">
          {t("sources.corpus.latest")}
          <CopyReference value={formatCollectionVersionRef(corpus.latestVersion)} />
        </p>
      </div>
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
    </section>
  );
}
