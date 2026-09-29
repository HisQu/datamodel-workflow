import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { createThreadApi } from "../../threads/api";
import { SavedArtifactCandidate, Thread } from "../../threads/types";
import { useThreadList } from "../../threads/useThreadList";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";

interface Props {
  api: ApiClient; thread: Thread; alias: string; kind: string; busy: boolean;
  value: SavedArtifactCandidate | null; onChange: (candidate: SavedArtifactCandidate | null) => void;
}

function SavedOutputLabel({ candidate }: { candidate: SavedArtifactCandidate }) {
  const { t, i18n } = useTranslation();
  const date = candidate.created_at ? new Date(candidate.created_at) : null;
  return <>{candidate.selector.stage_id} · {t(`threads.savedInputSourceType.${candidate.source_type}`)}
    {candidate.draft_revision != null && ` · ${t("threads.revision", { revision: candidate.draft_revision })}`}
    {date && !Number.isNaN(date.getTime()) && ` · ${date.toLocaleDateString(i18n.language)}`}</>;
}

function Choices({ api, thread, alias, kind, busy, onChange }: Omit<Props, "value">) {
  const { t } = useTranslation();
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const list = useThreadList(threadApi, undefined, thread.branch, "datamodel");
  const [sourceThreadId, setSourceThreadId] = useState(thread._id);
  const [sourceThread, setSourceThread] = useState(thread);
  const [items, setItems] = useState<SavedArtifactCandidate[]>([]);
  const [after, setAfter] = useState<number | null>(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);
  const serial = useRef(0);
  const availableThreads = [thread, ...list.threads.filter(item => item._id !== thread._id &&
    item._id !== sourceThread._id), ...(sourceThread._id !== thread._id ? [sourceThread] : [])];
  const load = (sourceId: string, sequence = 0) => {
    const request = ++serial.current;
    setLoading(true); setError(false);
    void threadApi.savedArtifacts(sourceId, kind, sequence).then(page => {
      if (request !== serial.current) return;
      setItems(previous => sequence ? [...previous, ...page.items] : page.items);
      setAfter(page.next_after_sequence);
    }).catch(() => { if (request === serial.current) setError(true); })
      .finally(() => { if (request === serial.current) setLoading(false); });
  };
  useEffect(() => {
    setItems([]); setAfter(0); load(sourceThreadId);
    return () => { serial.current += 1; };
    // A new picker mounts for a changed thread or kind; source selection is its only local scope change.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourceThreadId]);
  const chooseThread = (id: string) => {
    serial.current += 1;
    setSourceThread(availableThreads.find(item => item._id === id) ?? thread);
    setSourceThreadId(id); setItems([]); setAfter(0); setError(false);
  };
  return <>
    <label className={FORM_LABEL_CLASS} htmlFor={`saved-input-search-${alias}`}>{t("threads.find")}</label>
    <input id={`saved-input-search-${alias}`} className={FORM_CONTROL_CLASS} value={list.queryInput}
      onChange={event => list.setQueryInput(event.target.value)} maxLength={120}
      placeholder={t("threads.findPlaceholder")} />
    {list.error && <p className="threads-hint">{t("threads.savedInputThreadsUnavailable")}
      <AppButton size="xs" onClick={() => void list.reload()}>{t("threads.retry")}</AppButton></p>}
    <label className={FORM_LABEL_CLASS} htmlFor={`saved-input-thread-${alias}`}>{t("threads.savedInputThread")}</label>
    <select id={`saved-input-thread-${alias}`} className={FORM_CONTROL_CLASS} value={sourceThreadId}
      onChange={event => chooseThread(event.target.value)} disabled={busy}>
      {availableThreads.map(item => <option key={item._id} value={item._id}>
        {item.intent_preview || item.message_preview || t("threads.untitled")}{item._id === thread._id ?
          ` (${t("threads.savedInputCurrentThread")})` : ""}
        {item.documents?.length ? ` · ${item.documents.map(document => document.document_id).join(", ")}` : ""}</option>)}
    </select>
    {list.hasMore && <AppButton size="xs" disabled={list.loadingMore} onClick={() => void list.loadMore()}>
      {t("threads.loadMore")}</AppButton>}
    {loading && <p role="status" className="threads-hint">{t("threads.loadingList")}</p>}
    {error && <p role="alert" className="threads-hint">{t("threads.savedInputUnavailable")}
      <AppButton size="xs" onClick={() => load(sourceThreadId)}>{t("threads.retry")}</AppButton></p>}
    {!loading && !error && !items.length && <p className="threads-hint">{t("threads.savedInputEmpty")}</p>}
    <ul>{items.map(item => <li key={JSON.stringify(item.selector)}><AppButton size="xs" disabled={busy}
      onClick={() => onChange(item)}><SavedOutputLabel candidate={item} /></AppButton></li>)}</ul>
    {after !== null && after > 0 && <AppButton size="xs" disabled={loading}
      onClick={() => load(sourceThreadId, after)}>{t("threads.loadMore")}</AppButton>}
  </>;
}

export default function SavedArtifactPicker({ api, thread, alias, kind, busy, value, onChange }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const details = useRef<HTMLDetailsElement>(null);
  return <div className="threads-model-detail">
    <strong>{t("threads.recipeSavedInputAlias", { alias })} ·
      {" "}{t(`threads.recipePort.${kind}`, { defaultValue: kind })}</strong>
    {value ? <div className="threads-hint"><SavedOutputLabel candidate={value} />
      <AppButton size="xs" disabled={busy} onClick={() => onChange(null)}>{t("threads.savedInputClear")}</AppButton>
      <details><summary>{t("threads.workflowExactReference")}</summary>
        <code className="break-all">{JSON.stringify(value.selector)}</code>
      </details></div> : <p className="threads-hint">{t("threads.savedInputRequired")}</p>}
    <details ref={details} onToggle={event => setOpen(event.currentTarget.open)}>
      <summary>{t("threads.savedInputChoose")}</summary>
      {open && <Choices key={`${thread._id}:${alias}:${kind}`} api={api} thread={thread} alias={alias} kind={kind} busy={busy}
        onChange={candidate => {
          onChange(candidate);
          if (details.current) details.current.open = false;
          setOpen(false);
        }} />}
    </details>
  </div>;
}
