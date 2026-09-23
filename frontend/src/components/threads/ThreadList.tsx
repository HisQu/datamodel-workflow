import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { Thread } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";

interface Props {
  threads: Thread[];
  activeId?: string | null;
  documentId?: string;
  loading: boolean;
  loadingMore: boolean;
  hasMore: boolean;
  error: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
  onRefresh: () => void;
  onLoadMore: () => void;
}

export default function ThreadList({ threads, activeId, documentId, loading, loadingMore, hasMore, error,
  onSelect, onNew, onRefresh, onLoadMore }: Props) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const normalized = query.trim().toLocaleLowerCase();
  const shown = threads.filter(thread => !normalized ||
    thread.intent_preview?.toLocaleLowerCase().includes(normalized) ||
    thread._id.toLocaleLowerCase().includes(normalized) ||
    thread.documents.some(document => document.document_id.toLocaleLowerCase().includes(normalized)));
  return <aside className="threads-list" aria-label={t("threads.listTitle")}>
    <div className="threads-section-heading"><h2>{documentId ? t("threads.forRecord", { id: documentId }) : t("threads.listTitle")}</h2>
      <AppButton size="sm" onClick={onNew}>{t("threads.new")}</AppButton></div>
    <label className="threads-search-label" htmlFor={documentId ? "record-thread-search" : "thread-search"}>{t("threads.find")}</label>
    <input id={documentId ? "record-thread-search" : "thread-search"} className={FORM_CONTROL_CLASS} value={query}
      onChange={event => setQuery(event.target.value)} placeholder={t("threads.findPlaceholder")} />
    <AppButton size="xs" onClick={onRefresh} disabled={loading}>{t("threads.refresh")}</AppButton>
    {error && <p role="alert" className="threads-error">{error}</p>}
    {loading && <p role="status">{t("threads.loadingList")}</p>}
    {!loading && !error && threads.length === 0 && <p className="threads-empty">{t("threads.emptyList")}</p>}
    {!loading && threads.length > 0 && shown.length === 0 && <p className="threads-empty">{t("threads.noMatches")}</p>}
    <ul className="threads-list-items">{shown.map(thread => <li key={thread._id}>
      <button type="button" className={`threads-list-card ${activeId === thread._id ? "threads-list-card-active" : ""}`}
        aria-current={activeId === thread._id ? "true" : undefined} onClick={() => onSelect(thread._id)}>
        <strong>{thread.intent_preview || t("threads.untitled")}</strong>
        <span>{thread.documents.map(document => document.document_id).join(", ")}</span>
        <small>{t(`threads.task.${thread.task}`)} · {t(`threads.status.${thread.status}`)} · {new Date(thread.updated_at).toLocaleDateString()}</small>
      </button>
    </li>)}</ul>
    {hasMore && <AppButton fullWidth onClick={onLoadMore} disabled={loadingMore}>{loadingMore ? t("threads.loadingList") : t("threads.loadMore")}</AppButton>}
  </aside>;
}
