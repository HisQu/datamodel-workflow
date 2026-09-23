import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { AnnotationDraft, AnnotationEntity, Thread, ThreadItem } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import ThreadDraftEditor from "./ThreadDraftEditor";

interface Props {
  thread: Thread;
  items: ThreadItem[];
  loading: boolean;
  busy: boolean;
  error: string | null;
  conflict: boolean;
  onRefresh: () => void;
  onOpenDocument: (documentId: string) => void;
  onEdit: (draft: AnnotationDraft) => Promise<boolean>;
  onAccept: () => Promise<void>;
  onRetry: () => Promise<void>;
  onStatus: (action: "cancel" | "reject") => Promise<void>;
  onGenerateSaved: () => void;
  onUpdateDocuments: (documentIds: string[]) => Promise<boolean>;
  onAddNote: (text: string) => Promise<boolean>;
}

export default function ThreadDetail({ thread, items, loading, busy, error, conflict, onRefresh, onOpenDocument,
  onEdit, onAccept, onRetry, onStatus, onGenerateSaved, onUpdateDocuments, onAddNote }: Props) {
  const { t } = useTranslation();
  const intent = items.find(item => item.type === "user_message")?.body.text ?? thread.intent_preview ?? "";
  const prepared = [...items].reverse().find(item => item.type === "attempt" && item.body.prepared)?.body.prepared;
  const draftItem = [...items].reverse().find(item => item.type === "draft" && item.item_id === thread.current_draft?.item_id);
  const savedDraft = draftItem?.body.content?.draft;
  const report = draftItem?.body.content?.report;
  const [edit, setEdit] = useState<AnnotationDraft | null>(null);
  const [dirty, setDirty] = useState(false);
  const [linkInput, setLinkInput] = useState("");
  const [note, setNote] = useState("");
  const cloneDraft = (draft: AnnotationDraft) => ({ header: draft.header.map(entity => ({ ...entity })),
    subentries: draft.subentries.map(section => section.map(entity => ({ ...entity }))) });
  const previousThreadId = useRef(thread._id);
  useEffect(() => {
    if (previousThreadId.current !== thread._id) {
      previousThreadId.current = thread._id;
      setDirty(false);
      setEdit(savedDraft ? cloneDraft(savedDraft) : null);
      setNote("");
      setLinkInput("");
    } else if (!dirty) {
      setEdit(savedDraft ? cloneDraft(savedDraft) : null);
    }
  }, [thread._id, draftItem?.item_id, savedDraft, dirty]);
  const labels = useMemo(() => prepared?.allowed_labels ?? [], [prepared]);
  const documentIds = thread.documents.map(document => document.document_id);
  const linkTarget = linkInput.trim();
  const canEditLinks = thread.status === "needs_input" || thread.status === "needs_review" || thread.status === "failed";
  const canEditDraft = (thread.status === "needs_input" || thread.status === "needs_review") && Boolean(thread.current_draft) && !busy;
  const status = t(`threads.status.${thread.status}`);
  const updateSection = (index: number, entities: AnnotationEntity[]) => {
    setEdit(previous => {
      if (!previous) return previous;
      if (index === -1) return { ...previous, header: entities };
      return { ...previous, subentries: previous.subentries.map((section, current) => current === index ? entities : section) };
    });
    setDirty(true);
  };
  return <article className="threads-detail" aria-label={t("threads.detail")}>
    <div className="threads-section-heading"><h2>{thread.intent_preview || intent.slice(0, 120) || t("threads.untitled")}</h2>
      <span className={`threads-status threads-status-${thread.status}`}>{status}</span></div>
    {intent && intent !== (thread.intent_preview || "") && <p className="threads-intent">{intent}</p>}
    <div className="threads-meta">
      <span>{t(`threads.task.${thread.task}`)}</span>
      <span>{t("threads.branch")}: {thread.branch}</span>
      <span>{t("threads.updated")}: {new Date(thread.updated_at).toLocaleString()}</span>
    </div>
    <details className="threads-links">
      <summary>{t("threads.manageRecords")}</summary>
      <div className="threads-chips">{documentIds.map(id => <span key={id} className="threads-chip">
        <button type="button" className="app-link" onClick={() => onOpenDocument(id)}>{id}</button>
        {canEditLinks && documentIds.length > (thread.task === "annotation" ? 1 : 0) && <button type="button" disabled={busy} aria-label={t("threads.removeRecord", { id })}
          onClick={() => onUpdateDocuments(documentIds.filter(value => value !== id))}>×</button>}
      </span>)}</div>
      {canEditLinks && <div className="threads-actions"><input aria-label={t("threads.addRecordId")} className={FORM_CONTROL_CLASS}
        value={linkInput} onChange={event => setLinkInput(event.target.value)} disabled={busy || documentIds.length >= 20}
        onKeyDown={event => { if (event.key === "Enter" && linkTarget && !documentIds.includes(linkTarget)) {
          event.preventDefault(); void onUpdateDocuments([...documentIds, linkTarget]).then(saved => { if (saved) setLinkInput(""); });
        } }} />
        <AppButton disabled={busy || !linkTarget || documentIds.includes(linkTarget) || documentIds.length >= 20}
          onClick={() => onUpdateDocuments([...documentIds, linkTarget]).then(saved => { if (saved) setLinkInput(""); })}>{t("threads.addRecord")}</AppButton></div>}
      {prepared?.document && <p className="threads-hint">{t("threads.frozenTarget", { id: prepared.document.document_id, revision: prepared.document.revision })}</p>}
    </details>
    {thread.status === "needs_input" && !thread.current_draft && <p className="threads-notice">{thread.task === "annotation" ? t("threads.savedOnly") : t("threads.discussionSaved")}</p>}
    {thread.task === "datamodel" && <p className="threads-hint">{t("threads.modellingUnavailable")}</p>}
    {thread.status === "queued" && <p className="threads-notice">{thread.retry_at ? t("threads.retryAt", { time: new Date(thread.retry_at).toLocaleString() }) : t("threads.queued")}</p>}
    {thread.status === "running" && <p className="threads-notice">{t("threads.running")}</p>}
    {thread.status === "failed" && <p className="threads-error">{t("threads.failed")}{thread.last_error ? `: ${thread.last_error}` : ""}</p>}
    {loading && <p role="status">{t("threads.loadingHistory")}</p>}
    {error && <p role="alert" className="threads-error">{error}</p>}
    {conflict && <p role="alert" className="threads-error">{t("threads.conflictPreserved")}</p>}
    <div className="threads-actions">
      <AppButton onClick={onRefresh} disabled={loading || busy}>{t("threads.refresh")}</AppButton>
      {thread.task === "annotation" && thread.status === "needs_input" && !thread.current_draft && <AppButton variant="primary" onClick={onGenerateSaved} disabled={busy}>{t("threads.generateAction")}</AppButton>}
      {thread.status === "failed" && <AppButton onClick={onRetry} disabled={busy}>{t("threads.retry")}</AppButton>}
      {(thread.status === "queued" || thread.status === "running") && <AppButton variant="danger" onClick={() => onStatus("cancel")} disabled={busy}>{t("threads.cancel")}</AppButton>}
      {(thread.status === "needs_review" || thread.status === "needs_input" || thread.status === "failed") && thread.current_draft && <AppButton variant="danger" onClick={() => onStatus("reject")} disabled={busy}>{t("threads.reject")}</AppButton>}
    </div>
    <section className="threads-notes">
      <h3>{t("threads.notes")}</h3>
      {items.filter(item => item.type === "user_message" && item.sequence > 1).map(item => <p key={item.item_id} className="threads-note">{item.body.text}</p>)}
      {(thread.status === "needs_input" || thread.status === "needs_review" || thread.status === "failed") && <>
        <label htmlFor="threads-note-input">{t("threads.addNote")}</label>
        <textarea id="threads-note-input" className={FORM_CONTROL_CLASS} rows={3} maxLength={16000} value={note}
          onChange={event => setNote(event.target.value)} disabled={busy} />
        <AppButton onClick={() => onAddNote(note.trim()).then(saved => { if (saved) setNote(""); })}
          disabled={busy || !note.trim()}>{t("threads.saveNote")}</AppButton>
      </>}
    </section>
    {edit && <section className="threads-review">
      <div className="threads-section-heading"><h3>{t("threads.draftReview")}</h3>
        <span>{t("threads.revision", { revision: thread.current_draft?.revision })}</span></div>
      <p>{t("threads.reviewHelp")}</p>
      {report && <div className={report.valid ? "threads-notice" : "threads-error"}>
        {report.valid ? t("threads.validDraft") : t("threads.invalidDraft")}
        {report.issues?.length > 0 && <ul>{report.issues.map((issue, index) => <li key={index}>{issue.location}: {issue.message}</li>)}</ul>}
      </div>}
      <ThreadDraftEditor title={t("threads.header")} text={prepared?.header?.text ?? ""} entities={edit.header} labels={labels} editable={canEditDraft}
        onChange={entities => updateSection(-1, entities)} />
      {edit.subentries.map((entities, index) => <ThreadDraftEditor key={index} title={t("threads.subentry", { number: index + 1 })}
        text={prepared?.subentries?.[index]?.text ?? ""} entities={entities} labels={labels} editable={canEditDraft}
        onChange={next => updateSection(index, next)} />)}
      <div className="threads-actions">
        {canEditDraft && <AppButton variant="primary" onClick={() => onEdit(edit).then(saved => { if (saved) setDirty(false); })} disabled={!dirty}>{t("threads.saveDraft")}</AppButton>}
        {thread.status === "needs_review" && report?.valid && !dirty && <AppButton variant="primary" onClick={onAccept} disabled={busy}>{t("threads.accept")}</AppButton>}
      </div>
    </section>}
    <details className="threads-history"><summary>{t("threads.history", { count: items.length })}</summary>
      <ol>{items.map(item => <li key={item.item_id}>
        <time>{new Date(item.created_at).toLocaleString()}</time> · {t(`threads.item.${item.type}`, { defaultValue: item.type })}
      </li>)}</ol>
    </details>
  </article>;
}
