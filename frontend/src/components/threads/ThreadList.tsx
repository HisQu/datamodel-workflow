import React from "react";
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
  query: string;
  onQueryChange: (query: string) => void;
  onSelect: (id: string) => void;
  onNew: () => void;
  onRetry: () => void;
  onLoadMore: () => void;
}

function actionableStatus(thread: Thread): string | null {
  if (thread.status === "needs_review" || thread.status === "failed" ||
      thread.status === "queued" || thread.status === "running" ||
      (thread.status === "needs_input" && thread.current_draft)) return thread.status;
  return null;
}

export default function ThreadList({ threads, activeId, documentId, loading, loadingMore, hasMore, error, query,
  onQueryChange, onSelect, onNew, onRetry, onLoadMore }: Props) {
  const { t } = useTranslation();
  return <aside className="threads-list" aria-label={t("threads.listTitle")}>
    <div className="threads-section-heading"><h2>{documentId ? t("threads.forRecord", { id: documentId }) : t("threads.listTitle")}</h2>
      <AppButton size="sm" onClick={onNew}>{t("threads.new")}</AppButton></div>
    <label className="threads-search-label" htmlFor={documentId ? "record-thread-search" : "thread-search"}>{t("threads.find")}</label>
    <input id={documentId ? "record-thread-search" : "thread-search"} className={FORM_CONTROL_CLASS} value={query} maxLength={120}
      onChange={event => onQueryChange(event.target.value)} placeholder={t("threads.findPlaceholder")} />
    {error && <div role="alert" className="threads-error">{error} <AppButton size="xs" onClick={onRetry}>{t("threads.retry")}</AppButton></div>}
    {loading && <p role="status">{t("threads.loadingList")}</p>}
    {!loading && !error && threads.length === 0 && <p className="threads-empty">{query ? t("threads.noMatches") : t("threads.emptyList")}</p>}
    <ul className="threads-list-items">{threads.map(thread => <li key={thread._id}>
      <button type="button" className={`threads-list-card ${activeId === thread._id ? "threads-list-card-active" : ""}`}
        aria-current={activeId === thread._id ? "true" : undefined} onClick={() => onSelect(thread._id)}>
        <strong>{thread.intent_preview || t("threads.untitled")}</strong>
        {thread.message_preview && thread.message_preview !== thread.intent_preview && <span>{thread.message_preview}</span>}
        {thread.documents.length > 0 && <small>{thread.documents.map(document => document.document_id).join(", ")}</small>}
        <small>{new Date(thread.updated_at).toLocaleDateString()}
          {actionableStatus(thread) && <> · {t(`threads.status.${actionableStatus(thread)}`)}</>}
        </small>
      </button>
    </li>)}</ul>
    {hasMore && <AppButton fullWidth onClick={onLoadMore} disabled={loadingMore}>{loadingMore ? t("threads.loadingList") : t("threads.loadMore")}</AppButton>}
  </aside>;
}
