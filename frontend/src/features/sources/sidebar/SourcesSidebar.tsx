import { ArrowUpTrayIcon } from "@heroicons/react/24/outline";
import { useCallback, useEffect, useState } from "react";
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
import { ANY_ATTACHED, type AttachedFilter } from "../../../api/content/searchApi";
import type { DocumentOrder } from "../../../api/content/sourcesApi";
import { CorpusSearch } from "../../search";
import { useCorpusSelection } from "../corpus/corpusSelectionContext";
import ShownCorporaChoice from "../corpus/ShownCorporaChoice";
import { useImportPreparation } from "../import/useImportPreparation";
import { narrowingCount } from "../../search";
import DocumentList from "./DocumentList";
import DocumentOrderChoice from "./DocumentOrderChoice";
import DocumentNavigationControls from "./DocumentNavigationControls";
import OpenDocumentForm from "./OpenDocumentForm";
import { useDocumentList } from "./useDocumentList";
import { useDocumentNavigation } from "./useDocumentNavigation";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { labelOf, useVersionLabels } from "../../versions/labels/useVersionLabels";

const NO_CORPORA: readonly CorpusSummary[] = [];

/**
 * The Documents sidebar: previous, random and next at the very top (F41), opening by reference, DMW's one
 * search over the shown corpora, the corpora it lists, and per shown corpus its document list. Hidden
 * corpora are not loaded (F20). The buttons browse the corpus worked in, or the first shown one; that
 * corpus's section renders them into the top slot, so each section keeps its own list. The search's
 * attached-data filter also filters the lists, and each document shows its most developed form (F88).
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
  const [attached, setAttached] = useState<AttachedFilter>(ANY_ATTACHED);
  const [order, setOrder] = useState<DocumentOrder>("creation");
  // The open document's corpus, as the section listing it reports; this pane's own, so the
  // split view's two panes never fight over the stored choice.
  const [openIn, setOpenIn] = useState<OpenDocumentCorpus | null>(null);
  const selectedDocumentId = useSelectedDocumentId();
  const reportOpenIn = useCallback((found: OpenDocumentCorpus) => {
    setOpenIn((held) => (held?.documentId === found.documentId && held.corpusId === found.corpusId ? held : found));
  }, []);
  const openCorpusId = openIn?.documentId === selectedDocumentId ? openIn.corpusId : null;
  const browsed =
    shown.find((corpus) => corpus.corpusId === openCorpusId) ??
    shown.find((corpus) => corpus.corpusId === selectedCorpus?.corpusId) ??
    shown[0] ??
    null;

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
          attached={{ filter: attached, onFilterChange: setAttached }}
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
          onHoldsOpenDocument={reportOpenIn}
          listed={{ attached, order, onOrderChange: setOrder }}
        />
      ))}
    </div>
  );
}

/**
 * The corpus's latest version by its label, "Latest version 1.2.0" (F77, F92; ADR-0033: a corpus
 * labels itself), never by its ID. Until the label is read, or without one, "Latest version"
 * alone. The exact reference is for citing, behind the copy button.
 */
function LatestCorpusVersion({ corpus }: { corpus: CorpusSummary }) {
  const { t } = useTranslation();
  const projectId = useProjects().selectedProjectId ?? "";
  const reference = formatCollectionVersionRef(corpus.latestVersion);
  const labels = useVersionLabels(projectId, { itemVersions: [], collectionVersions: projectId === "" ? [] : [reference] });
  const label = labelOf(labels, reference);
  return (
    <p className="app-text-muted flex items-center gap-1 px-1 text-xs">
      {label === null ? t("sources.corpus.latest") : t("sources.corpus.latestLabelled", { version: label.version })}
      <CopyReference value={reference} />
    </p>
  );
}

/** The document this pane shows, from its address. */
function useSelectedDocumentId(): string | null {
  const documentMatch = useMatch(ROUTE_PATTERNS.sourceDocument);
  return parseDocumentAddress(documentMatch?.params.documentAddress)?.documentId ?? null;
}

interface OpenDocumentCorpus {
  readonly documentId: string;
  readonly corpusId: string;
}

interface CorpusDocumentsProps {
  corpus: CorpusSummary;
  /** Where this corpus's previous, random and next go while it is the one browsed; else `null`. */
  navigationSlot: HTMLElement | null;
  /** Its loaded list holds the open document, however that was opened. */
  onHoldsOpenDocument: (found: OpenDocumentCorpus) => void;
  /** Which documents the list keeps, and their order: one choice for every corpus listed. */
  listed: { readonly attached: AttachedFilter; readonly order: DocumentOrder; readonly onOrderChange: (order: DocumentOrder) => void };
}

/**
 * One corpus's documents; using them makes it the corpus worked in. Holding the open document,
 * however it was opened (a search hit, a reference, a link), makes the top buttons browse it
 * in this pane (F41).
 */
function CorpusDocuments({ corpus, navigationSlot, onHoldsOpenDocument, listed }: CorpusDocumentsProps) {
  const { t } = useTranslation();
  const { selectCorpus } = useCorpusSelection();
  const selectedDocumentId = useSelectedDocumentId();
  const list = useDocumentList(corpus.latestVersion, listed.attached, listed.order);
  const navigation = useDocumentNavigation(corpus.latestVersion, list.totalDocumentCount, list.documents, selectedDocumentId, listed.attached);
  const listAvailable = list.firstPage.status === "loaded";
  const holdsOpenDocument = selectedDocumentId !== null && list.documents.some((document) => document.ref.documentId === selectedDocumentId);
  useEffect(() => {
    if (holdsOpenDocument) onHoldsOpenDocument({ documentId: selectedDocumentId, corpusId: corpus.corpusId });
  }, [holdsOpenDocument, selectedDocumentId, corpus.corpusId, onHoldsOpenDocument]);

  return (
    <section className="space-y-4" aria-label={corpus.name} onClickCapture={() => { selectCorpus(corpus.corpusId); }}>
      <div className="space-y-1">
        <p className="app-title px-1 text-sm font-semibold">{corpus.name}</p>
        <LatestCorpusVersion corpus={corpus} />
      </div>
      <RenderInSlot slot={navigationSlot}>
        <DocumentNavigationControls navigation={navigation} enabled={listAvailable && list.totalDocumentCount > 0} />
        {navigation.navigationError ? <ErrorNotice error={navigation.navigationError} compact={true} /> : null}
      </RenderInSlot>
      <nav aria-label={t("sources.list.title")}>
        <div className="mb-2 flex items-center justify-between gap-2 px-1">
          <p className={`${FORM_SECTION_TITLE_CLASS} text-[11px]`}>
            {t("sources.list.titleWithCount", { count: list.totalDocumentCount })}
          </p>
          <DocumentOrderChoice order={listed.order} onOrderChange={listed.onOrderChange} />
        </div>
        <LoadStatus state={list.firstPage} loadingLabel={t("common.loading")} onRetry={list.reload} compact />
        {listAvailable ? (
          <DocumentList
            filtered={narrowingCount(listed.attached) > 0}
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
