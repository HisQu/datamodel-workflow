import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError } from "../../utils/apiError";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import SourceRevisionPanel from "./SourceRevisionPanel";
import RelatedThreads from "../../application/RelatedThreads";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import CorpusImportPanel from "./CorpusImportPanel";
import { useCorpusRecords } from "./useCorpusRecords";

interface Props {
  selectedDocumentId: string | null;
  onSelectDocument: (documentId: string) => void;
  onOpenThread: (documentId: string, threadId: string | null, create?: boolean) => void;
}

export default function CorpusWorkspace({ selectedDocumentId, onSelectDocument, onOpenThread }: Props) {
  const { t } = useTranslation();
  const { activeBranch } = useOntologyBranch();
  const [query, setQuery] = useState("");
  const { records, nextAfter, loading, error, refresh, loadMore } = useCorpusRecords({ query, limit: 50 });
  const [revisionKey, setRevisionKey] = useState(0);
  const errorText = error instanceof ApiError && error.status === 409 ? t("corpus.listChanged") :
    error instanceof Error ? error.message : error ? t("corpus.loadFailed") : "";
  useEffect(() => {
    const workspace = document.querySelector<HTMLElement>(".app-workspace-main");
    if (workspace) workspace.scrollTop = 0;
  }, [selectedDocumentId]);
  const activated = () => { setRevisionKey(key => key + 1); refresh(); };

  return <div className="mx-auto max-w-6xl space-y-5 py-5">
    <div><h1 className="app-title text-xl font-semibold">{t("corpus.sources")}</h1>
      <p className="app-help-text">{t("corpus.sourcesHelp")}</p></div>
    <details className="app-card p-4"><summary className="app-title cursor-pointer font-semibold">{t("corpus.importTitle")}</summary>
      <div className="mt-4"><CorpusImportPanel onActivated={activated} /></div>
    </details>
    <div className="grid gap-5 lg:grid-cols-[minmax(15rem,20rem)_minmax(0,1fr)]">
      <section className={`app-card space-y-3 p-4 ${selectedDocumentId ? "order-2 lg:order-1" : ""}`} aria-label={t("corpus.records")}>
        <h2 className="app-title font-semibold">{t("corpus.records")}</h2>
        <input className={FORM_CONTROL_CLASS} value={query} maxLength={120} onChange={event => setQuery(event.target.value)}
          aria-label={t("corpus.findRecordIdPrefix")} placeholder={t("corpus.findRecordIdPrefix")} />
        {query.trim() && <AppButton size="sm" variant="ghost" onClick={() => onSelectDocument(query.trim())}>
          {t("threads.useExactRecordId")}
        </AppButton>}
        {errorText && <div className="space-y-2">
          <p className="app-error-text" role="alert">{errorText}</p>
          <AppButton size="sm" disabled={loading} onClick={refresh}>{t("corpus.refreshList")}</AppButton>
        </div>}
        {!loading && !records.length && !error && <p className="app-help-text">{t(query.trim() ? "corpus.noMatchingRecords" : "corpus.noRecords")}</p>}
        <div className="max-h-[36rem] overflow-y-auto app-divide-y">
          {records.map(record => <button type="button" key={record.document_id} aria-pressed={record.document_id === selectedDocumentId}
            className={`app-nav-item block w-full px-2 py-3 text-left ${record.document_id === selectedDocumentId ? "app-nav-item-active" : ""}`}
            onClick={() => onSelectDocument(record.document_id)}>
            <strong className="block break-all">{record.document_id}</strong>
            <span className="app-help-text line-clamp-2 break-words">{record.preview}</span>
          </button>)}
        </div>
        {nextAfter && <AppButton size="sm" disabled={loading} onClick={loadMore}>{t("corpus.loadMore")}</AppButton>}
        {loading && <p role="status">{t("common.loading")}</p>}
      </section>
      <div className={`min-w-0 space-y-5 ${selectedDocumentId ? "order-1 lg:order-2" : ""}`}>
        {selectedDocumentId ? <>
          <section className="app-card space-y-3 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="app-title text-lg font-semibold break-all">{selectedDocumentId}</h2>
            </div>
            <SourceRevisionPanel key={`${selectedDocumentId}:${revisionKey}`} documentId={selectedDocumentId}
              initiallyOpen showDerivatives />
          </section>
          <section className="app-card"><RelatedThreads documentId={selectedDocumentId} branch={activeBranch}
            onSelect={threadId => onOpenThread(selectedDocumentId, threadId)}
            onNew={() => onOpenThread(selectedDocumentId, null, true)} /></section>
        </> : <section className="app-card p-4"><p className="app-help-text">{t("corpus.selectRecord")}</p></section>}
      </div>
    </div>
  </div>;
}
