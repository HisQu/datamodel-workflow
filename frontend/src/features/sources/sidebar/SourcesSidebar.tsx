import { ArrowUpTrayIcon } from "@heroicons/react/24/outline";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useMatch, useNavigate } from "react-router";
import type { CorpusSummary } from "../../../api/content/corporaApi";
import { appPaths, ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useProjects } from "../../../projects/projectContext";
import { formatCollectionVersionRef, parseDocumentAddress } from "../../../shared/references/contentReferences";
import CopyReference from "../../../ui/content/CopyReference";
import AppButton from "../../../ui/buttons/AppButton";
import RenderInSlot from "../../../ui/layout/RenderInSlot";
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
 * The Documents sidebar: previous, random and next at the very top (F41), opening by reference, DMW's one
 * search over the shown corpora, the corpora it lists, and per shown corpus its document list. Hidden
 * corpora are not loaded (F20). The buttons browse the corpus worked in, or the first shown one; that
 * corpus's section renders them into the top slot, so each section keeps its own list.
 */
export default function SourcesSidebar() {
  const { t } = useTranslation();
  const projects = useProjects();
  const { corpora, selectedCorpus, hiddenCorpusIds, reloadCorpora } = useCorpusSelection();
  const loaded = corpora?.status === "loaded" ? corpora.value : NO_CORPORA;
  const shown = loaded.filter((corpus) => !hiddenCorpusIds.has(corpus.corpusId));
  const startImport = useImportPreparation();
  const navigate = useNavigate();
  const [navigationSlot, setNavigationSlot] = useState<HTMLDivElement | null>(null);
  const browsed = shown.find((corpus) => corpus.corpusId === selectedCorpus?.corpusId) ?? shown[0] ?? null;

  return (
    <div className="space-y-4 px-3 py-4">
      <div ref={setNavigationSlot} className="space-y-2 empty:hidden" />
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
        <CorpusDocuments
          key={`${corpus.corpusId}@${corpus.latestVersion.commit}`}
          corpus={corpus}
          navigationSlot={corpus.corpusId === browsed?.corpusId ? navigationSlot : null}
        />
      ))}
    </div>
  );
}

interface CorpusDocumentsProps {
  corpus: CorpusSummary;
  /** Where this corpus's previous, random and next go while it is the one browsed; else `null`. */
  navigationSlot: HTMLElement | null;
}

/**
 * One corpus's documents; using them, or opening one of them by any way (a search hit, a
 * reference, a link), makes it the corpus worked in, so the top buttons browse it (F41).
 */
function CorpusDocuments({ corpus, navigationSlot }: CorpusDocumentsProps) {
  const { t } = useTranslation();
  const { selectedCorpus, selectCorpus } = useCorpusSelection();
  const documentMatch = useMatch(ROUTE_PATTERNS.sourceDocument);
  const selectedDocumentId = parseDocumentAddress(documentMatch?.params.documentAddress)?.documentId ?? null;
  const list = useDocumentList(corpus.latestVersion);
  const navigation = useDocumentNavigation(corpus.latestVersion, list.totalDocumentCount, list.documents, selectedDocumentId);
  const listAvailable = list.firstPage.status === "loaded";
  const holdsOpenDocument = selectedDocumentId !== null && list.documents.some((document) => document.ref.documentId === selectedDocumentId);
  const workedIn = selectedCorpus?.corpusId === corpus.corpusId;
  useEffect(() => {
    if (holdsOpenDocument && !workedIn) selectCorpus(corpus.corpusId);
  }, [holdsOpenDocument, workedIn, corpus.corpusId, selectCorpus]);

  return (
    <section className="space-y-4" aria-label={corpus.name} onClickCapture={() => { selectCorpus(corpus.corpusId); }}>
      <div className="space-y-1">
        <p className="app-title px-1 text-sm font-semibold">{corpus.name}</p>
        <p className="app-text-muted flex items-center gap-1 px-1 text-xs">
          {t("sources.corpus.latest")}
          <CopyReference value={formatCollectionVersionRef(corpus.latestVersion)} />
        </p>
      </div>
      <RenderInSlot slot={navigationSlot}>
        <DocumentNavigationControls navigation={navigation} enabled={listAvailable && list.totalDocumentCount > 0} />
        {navigation.navigationError ? <ErrorNotice error={navigation.navigationError} compact={true} /> : null}
      </RenderInSlot>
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
