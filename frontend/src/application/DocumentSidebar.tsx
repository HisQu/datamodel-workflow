import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ArrowLeftIcon, ArrowRightIcon, ChevronLeftIcon } from "@heroicons/react/24/outline";
import AppButton from "../components/ui/AppButton";
import IconButton from "../components/ui/IconButton";
import { useCorpusRecords } from "../components/source/useCorpusRecords";
import type { DocumentIdentity } from "../documents/DocumentWorkspace";

/** The document drawer uses the same corpus search as imports and source selection. */
export default function DocumentSidebar({ selectedId, onSelect, onClose, onPipeline }: {
  selectedId?: string; onSelect: (reference: DocumentIdentity) => void; onClose: () => void;
  onPipeline: () => void;
}) {
  const { t } = useTranslation();
  const [search, setSearch] = useState("");
  const { records, loading, error, nextAfter, loadMore, refresh } = useCorpusRecords({ query: search, limit: 50 });
  const selectedIndex = records.findIndex(item => item.document_id === selectedId);
  function selectIndex(index: number) { if (records[index]) onSelect({ corpus_id: records[index].current.corpus_id, document_id: records[index].document_id }); }
  return <aside className="app-record-sidebar application-document-sidebar app-surface" aria-label={t("corpus.records")}>
    <div className="flex h-16 items-center justify-between gap-1 px-3 app-divider-bottom">
      <IconButton aria-label={t("app.previous")} disabled={selectedIndex <= 0} onClick={() => selectIndex(selectedIndex - 1)}><ArrowLeftIcon className="h-4 w-4" /></IconButton>
      <AppButton size="sm" disabled={!records.length || loading} onClick={() => selectIndex(Math.floor(Math.random() * records.length))}>{t("drawer.random")}</AppButton>
      <IconButton aria-label={t("app.next")} disabled={selectedIndex < 0 || selectedIndex >= records.length - 1} onClick={() => selectIndex(selectedIndex + 1)}><ArrowRightIcon className="h-4 w-4" /></IconButton>
      <IconButton aria-label={t("common.close")} onClick={onClose}><ChevronLeftIcon className="h-4 w-4" /></IconButton>
    </div>
    <div className="space-y-3 p-3">
      <AppButton fullWidth onClick={onPipeline}>{t("pipelines.title")}</AppButton>
      <label className="app-label" htmlFor="document-search">{t("corpus.records")}</label>
      <input id="document-search" className="app-input w-full" value={search} maxLength={120}
        onChange={event => setSearch(event.target.value)} placeholder={t("corpus.findRecordIdPrefix")} />
      {!!error && <div role="alert"><p className="app-error-text">{error instanceof Error ? error.message : t("corpus.loadFailed")}</p>
        <AppButton size="xs" onClick={refresh}>{t("corpus.refreshList")}</AppButton></div>}
      {loading && <p role="status">{t("common.loading")}</p>}
    </div>
    <ul className="app-divide-y">{records.map(record => <li key={record.document_id}>
      <button type="button" className={`app-nav-item w-full px-4 py-3 text-left ${record.document_id === selectedId ? "app-nav-item-active" : ""}`}
        aria-current={record.document_id === selectedId ? "true" : undefined} onClick={() => onSelect({ corpus_id: record.current.corpus_id, document_id: record.document_id })}>
        <strong>{record.document_id}</strong><span className="app-help-text block line-clamp-2">{record.preview}</span>
      </button>
    </li>)}</ul>
    {nextAfter && <AppButton size="sm" fullWidth disabled={loading} onClick={loadMore}>{t("corpus.loadMore")}</AppButton>}
  </aside>;
}
