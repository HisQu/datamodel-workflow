import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../../auth/AuthContext";
import { corpusImportApi, CorpusRecord } from "../../api/corpusImports";
import { ApiError } from "../../utils/apiError";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import SourceRevisionPanel from "./SourceRevisionPanel";
import RecordThreadsPanel from "../threads/RecordThreadsPanel";
import CorpusImportPanel from "./CorpusImportPanel";

interface Props {
  selectedDocumentId: string | null;
  onSelectDocument: (documentId: string) => void;
  onOpenThread: (documentId: string, threadId: string | null, create?: boolean) => void;
}

export default function CorpusWorkspace({ selectedDocumentId, onSelectDocument, onOpenThread }: Props) {
  const { t } = useTranslation();
  const tRef = useRef(t);
  tRef.current = t;
  const { fetchJSON } = useAuth();
  const api = useMemo(() => corpusImportApi(fetchJSON), [fetchJSON]);
  const [records, setRecords] = useState<CorpusRecord[]>([]);
  const [nextAfter, setNextAfter] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [revisionKey, setRevisionKey] = useState(0);
  const loadSerial = useRef(0);
  const load = useCallback(async (after?: string) => {
    const serial = ++loadSerial.current;
    setLoading(true); setError("");
    try {
      const page = await api.records(after);
      if (serial !== loadSerial.current) return;
      setRecords(previous => {
        if (!after) return page.items;
        const seen = new Set(previous.map(item => item.document_id));
        return [...previous, ...page.items.filter(item => !seen.has(item.document_id))];
      });
      setNextAfter(page.next_after);
    } catch (cause) {
      if (serial !== loadSerial.current) return;
      if (cause instanceof ApiError && cause.status === 409) {
        setRecords([]); setNextAfter(null);
        setError(tRef.current("corpus.listChanged"));
      } else setError(cause instanceof Error ? cause.message : tRef.current("corpus.loadFailed"));
    }
    finally { if (serial === loadSerial.current) setLoading(false); }
  }, [api]);
  useEffect(() => { const serial = loadSerial; void load(); return () => { ++serial.current; }; }, [load]);
  useEffect(() => {
    const workspace = document.querySelector<HTMLElement>(".app-workspace-main");
    if (workspace) workspace.scrollTop = 0;
  }, [selectedDocumentId]);
  const visible = records.filter(record => record.document_id.toLocaleLowerCase().includes(query.toLocaleLowerCase())
    || record.preview.toLocaleLowerCase().includes(query.toLocaleLowerCase()));
  const activated = () => { setRevisionKey(key => key + 1); void load(); };

  return <div className="mx-auto max-w-6xl space-y-5 py-5">
    <div><h1 className="app-title text-xl font-semibold">{t("corpus.sources")}</h1>
      <p className="app-help-text">{t("corpus.sourcesHelp")}</p></div>
    <details className="app-card p-4"><summary className="app-title cursor-pointer font-semibold">{t("corpus.importTitle")}</summary>
      <div className="mt-4"><CorpusImportPanel onActivated={activated} /></div>
    </details>
    <div className="grid gap-5 lg:grid-cols-[minmax(15rem,20rem)_minmax(0,1fr)]">
      <section className={`app-card space-y-3 p-4 ${selectedDocumentId ? "order-2 lg:order-1" : ""}`} aria-label={t("corpus.records")}>
        <h2 className="app-title font-semibold">{t("corpus.records")}</h2>
        <input className={FORM_CONTROL_CLASS} value={query} onChange={event => setQuery(event.target.value)}
          aria-label={t("corpus.findRecord")} placeholder={t("corpus.findRecord")} />
        {error && <div className="space-y-2">
          <p className="app-error-text" role="alert">{error}</p>
          <AppButton size="sm" disabled={loading} onClick={() => void load()}>{t("corpus.refreshList")}</AppButton>
        </div>}
        {!loading && !records.length && !error && <p className="app-help-text">{t("corpus.noRecords")}</p>}
        <div className="max-h-[36rem] overflow-y-auto app-divide-y">
          {visible.map(record => <button type="button" key={record.document_id} aria-pressed={record.document_id === selectedDocumentId}
            className={`app-nav-item block w-full px-2 py-3 text-left ${record.document_id === selectedDocumentId ? "app-nav-item-active" : ""}`}
            onClick={() => onSelectDocument(record.document_id)}>
            <strong className="block break-all">{record.document_id}</strong>
            <span className="app-help-text line-clamp-2 break-words">{record.preview}</span>
          </button>)}
        </div>
        {nextAfter && <AppButton size="sm" disabled={loading} onClick={() => void load(nextAfter)}>{t("corpus.loadMore")}</AppButton>}
        {loading && <p role="status">{t("common.loading")}</p>}
      </section>
      <div className={`min-w-0 space-y-5 ${selectedDocumentId ? "order-1 lg:order-2" : ""}`}>
        {selectedDocumentId ? <>
          <section className="app-card space-y-3 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="app-title text-lg font-semibold break-all">{selectedDocumentId}</h2>
            </div>
            <SourceRevisionPanel key={`${selectedDocumentId}:${revisionKey}`} documentId={selectedDocumentId} initiallyOpen />
          </section>
          <section className="app-card p-4"><RecordThreadsPanel documentId={selectedDocumentId}
            onOpenThread={threadId => onOpenThread(selectedDocumentId, threadId)}
            onNewThread={() => onOpenThread(selectedDocumentId, null, true)} /></section>
        </> : <section className="app-card p-4"><p className="app-help-text">{t("corpus.selectRecord")}</p></section>}
      </div>
    </div>
  </div>;
}
