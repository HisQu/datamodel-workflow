import React, { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { hasCurrentDraftReview, isArtifactDraft, Thread, ThreadItem } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import SourcePicker from "../source/SourcePicker";
import { briefDocumentRevision } from "../../types/documentRef";

interface Props {
  thread: Thread | null;
  items?: ThreadItem[];
  busy: boolean;
  onOpenDocument: (documentId: string) => void;
  onUpdateDocuments: (documentIds: string[], refreshDocumentIds?: string[]) => Promise<boolean>;
}

export default function LinkedRecordsPanel({ thread, items = [], busy, onOpenDocument, onUpdateDocuments }: Props) {
  const { t } = useTranslation();
  const [input, setInput] = useState("");
  useEffect(() => setInput(""), [thread?._id]);
  const ids = thread?.documents.map(document => document.document_id) ?? [];
  const referenceFor = (id: string) => thread?.documents.find(document => document.document_id === id);
  const target = input.trim();
  const canEdit = thread?.status === "needs_input" || thread?.status === "needs_review" || thread?.status === "failed";
  const currentDraft = items.find(item => item.type === "draft" && item.item_id === thread?.current_draft?.item_id);
  const currentContent = currentDraft?.type === "draft" ? currentDraft.body.content : undefined;
  const reviewed = Boolean(thread && (hasCurrentDraftReview(thread, items, "model_review") ||
    hasCurrentDraftReview(thread, items, "cq_review") || (isArtifactDraft(currentContent) ?
    hasCurrentDraftReview(thread, items, "artifact_review", currentContent.kind,
      currentContent.selected_artifact_stage_id) : false)));
  const canRefresh = !thread?.current_draft || (thread.status === "needs_input" && reviewed);
  const add = async () => {
    if (!target || ids.includes(target) || ids.length >= 20) return;
    if (await onUpdateDocuments([...ids, target])) setInput("");
  };
  return <nav className="threads-records" aria-label={t("threads.linkedRecords")}>
    <h2>{t("threads.linkedRecords")}</h2>
    {ids.length ? ids.map(id => <button className="threads-record-button" key={id} onClick={() => onOpenDocument(id)}>{id}</button>) :
      <p className="threads-empty">{t(thread ? "threads.noLinkedRecords" : "threads.noActiveRecord")}</p>}
    {thread && canEdit && <details className="threads-link-editor">
      <summary>{t("threads.manageRecords")}</summary>
      <ul>{ids.map(id => <li key={id}><span title={JSON.stringify(referenceFor(id))}>{id} · {t("threads.sourceRevision", { revision: briefDocumentRevision(referenceFor(id)?.revision ?? "") })}</span>
        {ids.length > (thread.task === "datamodel" ? 0 : 1) && <AppButton size="xs" variant="ghost" disabled={busy}
          aria-label={t("threads.removeRecord", { id })}
          onClick={() => onUpdateDocuments(ids.filter(value => value !== id))}>×</AppButton>}
      </li>)}</ul>
      <SourcePicker label={t("threads.chooseRecord")} disabled={busy || ids.length >= 20}
        excludeIds={ids} onSelect={record => onUpdateDocuments([...ids, record.document_id])} />
      <details><summary>{t("threads.exactRecordId")}</summary>
        <label htmlFor="threads-link-input">{t("threads.addRecordId")}</label>
        <input id="threads-link-input" className={FORM_CONTROL_CLASS} value={input} disabled={busy || ids.length >= 20}
          onChange={event => setInput(event.target.value)} onKeyDown={event => {
            if (event.key === "Enter") { event.preventDefault(); void add(); }
          }} />
        <AppButton size="sm" disabled={busy || !target || ids.includes(target) || ids.length >= 20} onClick={add}>{t("threads.useExactRecordId")}</AppButton>
      </details>
      <AppButton size="sm" disabled={busy || !canRefresh || ids.length === 0}
        title={t("threads.refreshSourcesHelp")}
        onClick={() => void onUpdateDocuments(ids, ids)}>{t("threads.refreshSources")}</AppButton>
    </details>}
  </nav>;
}
