import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { createThreadApi } from "../../threads/api";
import { ThreadBatch } from "../../threads/types";
import { ApiClient } from "../../api/client";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import GenerationModelPicker from "./GenerationModelPicker";
import { ModelSelection } from "../../types/modelCatalog";

interface Props {
  api: ApiClient;
  ownerId?: string | null;
  branch: string;
  ready: boolean;
  onOpenThread: (threadId: string) => void;
  expanded: boolean;
  onExpandedChange: (expanded: boolean) => void;
}

export function parseBatchDocuments(input: string): string[] {
  const ids = input.split(/[\n,;]+/).map(value => value.trim()).filter(Boolean);
  if (ids.length < 1 || ids.length > 20 || new Set(ids).size !== ids.length) {
    throw new Error("Enter 1–20 distinct document IDs.");
  }
  return ids;
}

export default function ThreadBatchPanel({ api, ownerId = null, branch, ready, onOpenThread, expanded, onExpandedChange }: Props) {
  const { t } = useTranslation();
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const [documents, setDocuments] = useState("");
  const [intent, setIntent] = useState("");
  const [batches, setBatches] = useState<ThreadBatch[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const pending = useRef<{ id: string; request: string } | null>(null);
  const requestSerial = useRef(0);
  const submitSerial = useRef(0);
  const currentBranch = useRef(branch);
  currentBranch.current = branch;
  const load = useCallback(async () => {
    const serial = ++requestSerial.current;
    try {
      const result = await threadApi.batches(branch);
      if (serial === requestSerial.current && currentBranch.current === branch) {
        setBatches(result); setError(null);
      }
    } catch (cause) {
      if (serial === requestSerial.current && currentBranch.current === branch)
        setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    }
  }, [threadApi, branch, t]);
  useEffect(() => { submitSerial.current += 1; setBusy(false);
    setBatches([]); setError(null); void load(); }, [load]);
  useEffect(() => {
    if (!expanded || document.visibilityState !== "visible" ||
      !batches.some(batch => batch.finished < batch.total)) return;
    const interval = window.setInterval(() => {
      if (document.visibilityState === "visible") void load();
    }, 3000);
    return () => window.clearInterval(interval);
  }, [batches, expanded, load]);
  useEffect(() => {
    if (!expanded) return;
    const refresh = () => { if (document.visibilityState === "visible") void load(); };
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    void load();
    return () => { window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh); };
  }, [expanded, load]);
  const start = async (selection: ModelSelection) => {
    const submittedBranch = branch;
    const serial = ++submitSerial.current;
    try {
      const document_ids = parseBatchDocuments(documents);
      const request = JSON.stringify([ownerId, branch, document_ids, intent.trim(), selection]);
      if (pending.current?.request !== request) pending.current = {
        id: `batch_${crypto.randomUUID().replace(/-/g, "")}`, request,
      };
      setBusy(true); setError(null);
      const id = pending.current.id;
      const result = await threadApi.startBatch({ batch_id: id, branch, task: "annotation",
        document_ids, intent: intent.trim(), selection });
      if (pending.current?.id === id && result.scheduling_state === "complete") pending.current = null;
      if (serial === submitSerial.current && currentBranch.current === submittedBranch) await load();
    } catch (cause) {
      if (serial === submitSerial.current && currentBranch.current === submittedBranch)
        setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    } finally { if (serial === submitSerial.current && currentBranch.current === submittedBranch) setBusy(false); }
  };
  const retry = async (batchId: string) => {
    const submittedBranch = branch;
    const serial = ++submitSerial.current;
    setBusy(true); setError(null);
    try {
      const result = await threadApi.retryBatchScheduling(batchId);
      if (result.scheduling_state === "complete" && pending.current?.id === batchId) pending.current = null;
      if (serial === submitSerial.current && currentBranch.current === submittedBranch) await load();
    } catch (cause) {
      if (serial === submitSerial.current && currentBranch.current === submittedBranch)
        setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    } finally { if (serial === submitSerial.current && currentBranch.current === submittedBranch) setBusy(false); }
  };
  return <section className="threads-batch-panel" aria-label={t("threads.batchTitle")}>
    <div className="threads-section-heading"><h2>{t("threads.batchTitle")}</h2>
      <AppButton size="sm" onClick={() => onExpandedChange(!expanded)} aria-expanded={expanded}>{expanded ? t("threads.batchHide") : t("threads.batchShow")}</AppButton>
    </div>
    {expanded && <>
      <p className="threads-hint">{t("threads.batchHelp")}</p>
      <label className={FORM_LABEL_CLASS} htmlFor="threads-batch-documents">{t("threads.batchDocuments")}</label>
      <textarea id="threads-batch-documents" className={FORM_CONTROL_CLASS} rows={3} value={documents}
        onChange={event => setDocuments(event.target.value)} disabled={busy} />
      <label className={FORM_LABEL_CLASS} htmlFor="threads-batch-intent">{t("threads.intent")}</label>
      <textarea id="threads-batch-intent" className={FORM_CONTROL_CLASS} rows={3} maxLength={16000}
        value={intent} onChange={event => setIntent(event.target.value)} disabled={busy} />
      {!ready && <p className="threads-notice">{t("threads.generationUnavailable")}</p>}
      {ready && <GenerationModelPicker api={api} useCase="ner" allowPersonal ownerId={ownerId} selectId="threads-batch-model"
        buttonLabel={t("threads.batchStart")} busy={busy}
        disabled={!documents.trim() || !intent.trim()} onGenerate={start} />}
      {error && <p role="alert" className="threads-error">{error}</p>}
      <div className="threads-section-heading"><h3>{t("threads.batchRecent")}</h3>
        <AppButton size="sm" onClick={() => void load()}>{t("threads.batchRefresh")}</AppButton></div>
      {batches.length === 0 && <p className="threads-hint">{t("threads.batchEmpty")}</p>}
      {batches.map(batch => <div key={batch.batch_id} className="threads-batch-result">
        <strong>{batch.batch_id}</strong> · {batch.finished}/{batch.total} {t("threads.batchFinished")}
        {batch.scheduling_state === "complete_with_errors" && <AppButton size="sm" disabled={busy}
          onClick={() => void retry(batch.batch_id)}>{t("threads.batchRetryScheduling")}</AppButton>}
        <ul>{batch.items.map(item => <li key={item.thread_id}>
          <AppButton size="sm" disabled={!item.scheduled} onClick={() => onOpenThread(item.thread_id)}>
            {item.document_id}</AppButton> · {item.status}{item.last_error ? ` · ${item.last_error}` : ""}
        </li>)}</ul>
      </div>)}
    </>}
  </section>;
}
