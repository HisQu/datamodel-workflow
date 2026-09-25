import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { createThreadApi, threadErrorMessage } from "../../threads/api";
import { ExtractionCandidate, ModelDraftRef, ThreadBatch } from "../../threads/types";
import { ApiClient } from "../../api/client";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import GenerationModelPicker from "./GenerationModelPicker";
import ThreadStatusBadge from "./ThreadStatusBadge";
import { ModelSelection } from "../../types/modelCatalog";

interface Props {
  api: ApiClient;
  ownerId?: string | null;
  branch: string;
  ready: boolean;
  savedExtractionReady?: boolean;
  extractionSource?: { documentIds: string[]; intent: string; modelDraft: ModelDraftRef } | null;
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

export default function ThreadBatchPanel({ api, ownerId = null, branch, ready, savedExtractionReady = false,
  extractionSource = null, onOpenThread, expanded, onExpandedChange }: Props) {
  const { t } = useTranslation();
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const [documents, setDocuments] = useState("");
  const [intent, setIntent] = useState("");
  const [batches, setBatches] = useState<ThreadBatch[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [candidate, setCandidate] = useState<ExtractionCandidate | null>(null);
  const [candidateLoading, setCandidateLoading] = useState(false);
  const [candidateError, setCandidateError] = useState<string | null>(null);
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
    setDocuments(extractionSource?.documentIds.join("\n") ?? "");
    setIntent(extractionSource?.intent ?? "");
    pending.current = null;
  }, [extractionSource]);
  useEffect(() => {
    let current = true;
    setCandidate(null); setCandidateError(null); setCandidateLoading(false);
    if (extractionSource && expanded && savedExtractionReady) {
      setCandidateLoading(true);
      void threadApi.extractionCandidate(extractionSource.modelDraft)
        .then(value => { if (current) setCandidate(value); })
        .catch(cause => { if (current) setCandidateError(threadErrorMessage(cause)); })
        .finally(() => { if (current) setCandidateLoading(false); });
    }
    return () => { current = false; };
  }, [threadApi, extractionSource, expanded, savedExtractionReady]);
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
  const exactCandidate = Boolean(candidate?.ready && extractionSource &&
    candidate.model_draft?.model_thread_id === extractionSource.modelDraft.model_thread_id &&
    candidate.model_draft?.draft_item_id === extractionSource.modelDraft.draft_item_id &&
    candidate.model_draft?.draft_revision === extractionSource.modelDraft.draft_revision);
  const start = async (selection: ModelSelection) => {
    const submittedBranch = branch;
    const serial = ++submitSerial.current;
    try {
      const document_ids = parseBatchDocuments(documents);
      if (extractionSource && (!exactCandidate || !candidate?.candidate_sha256)) {
        throw new Error(t("threads.draftBatchUnavailable"));
      }
      const request = JSON.stringify([ownerId, branch, document_ids, intent.trim(), selection,
        extractionSource?.modelDraft, candidate?.candidate_sha256]);
      if (pending.current?.request !== request) pending.current = {
        id: `batch_${crypto.randomUUID().replace(/-/g, "")}`, request,
      };
      setBusy(true); setError(null);
      const id = pending.current.id;
      await threadApi.startBatch({ batch_id: id, branch, task: extractionSource ? "extraction" : "annotation",
        document_ids, intent: intent.trim(), selection,
        ...(extractionSource && candidate ? { model_draft: extractionSource.modelDraft,
          candidate_sha256: candidate.candidate_sha256 } : {}) });
      if (pending.current?.id === id) pending.current = null;
      if (serial === submitSerial.current && currentBranch.current === submittedBranch) await load();
    } catch (cause) {
      if (serial === submitSerial.current && currentBranch.current === submittedBranch)
        setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    } finally { if (serial === submitSerial.current && currentBranch.current === submittedBranch) setBusy(false); }
  };
  return <section className="threads-batch-panel" aria-label={t(extractionSource ? "threads.draftBatchTitle" : "threads.batchTitle")}>
    <div className="threads-section-heading"><h2>{t(extractionSource ? "threads.draftBatchTitle" : "threads.batchTitle")}</h2>
      <AppButton size="sm" onClick={() => onExpandedChange(!expanded)} aria-expanded={expanded}>{expanded ? t("threads.batchHide") : t("threads.batchShow")}</AppButton>
    </div>
    {expanded && <>
      <p className="threads-hint">{t(extractionSource ? "threads.draftBatchHelp" : "threads.batchHelp")}</p>
      {extractionSource && <p className="threads-notice">{t("threads.extractionUsesModelDraft", {
        thread: extractionSource.modelDraft.model_thread_id, revision: extractionSource.modelDraft.draft_revision,
      })}</p>}
      <label className={FORM_LABEL_CLASS} htmlFor="threads-batch-documents">{t("threads.batchDocuments")}</label>
      <textarea id="threads-batch-documents" className={FORM_CONTROL_CLASS} rows={3} value={documents}
        onChange={event => setDocuments(event.target.value)} disabled={busy} />
      <label className={FORM_LABEL_CLASS} htmlFor="threads-batch-intent">{t("threads.intent")}</label>
      <textarea id="threads-batch-intent" className={FORM_CONTROL_CLASS} rows={3} maxLength={16000}
        value={intent} onChange={event => setIntent(event.target.value)} disabled={busy} />
      {extractionSource && candidateLoading && <p role="status">{t("threads.extractionLoadingCandidate")}</p>}
      {extractionSource && candidate?.ready && exactCandidate && <p className="threads-hint">{t("threads.draftBatchCandidate", {
        hash: candidate.candidate_sha256.slice(0, 12),
      })}</p>}
      {extractionSource && (!savedExtractionReady || candidateError || (candidate && !exactCandidate)) &&
        <p role="alert" className="threads-notice">{candidateError || candidate?.reason || t("threads.draftBatchUnavailable")}</p>}
      {!extractionSource && !ready && <p className="threads-notice">{t("threads.generationUnavailable")}</p>}
      {(extractionSource ? savedExtractionReady && exactCandidate : ready) &&
        <GenerationModelPicker api={api} useCase={extractionSource ? "ontology" : "ner"} allowPersonal ownerId={ownerId} selectId="threads-batch-model"
        buttonLabel={t("threads.batchStart")} busy={busy}
        disabled={!documents.trim() || !intent.trim() || candidateLoading} onGenerate={start} />}
      {error && <p role="alert" className="threads-error">{error}</p>}
      <div className="threads-section-heading"><h3>{t("threads.batchRecent")}</h3>
        <AppButton size="sm" onClick={() => void load()}>{t("threads.batchRefresh")}</AppButton></div>
      {batches.length === 0 && <p className="threads-hint">{t("threads.batchEmpty")}</p>}
      {batches.map(batch => <div key={batch.batch_id} className="threads-batch-result">
        <strong>{batch.batch_id}</strong> · {t(batch.task === "extraction" ? "threads.draftBatchTitle" : "threads.batchTitle")} · {batch.finished}/{batch.total} {t("threads.batchFinished")}
        <ul>{batch.items.map(item => <li key={item.thread_id}>
          <AppButton size="sm" onClick={() => onOpenThread(item.thread_id)}>
            {item.document_id}</AppButton> · <ThreadStatusBadge status={item.status} task={batch.task} compact />
            {batch.task === "extraction" ? ` · ${t(item.draft_item_id ? "threads.draftBatchReview" : "threads.draftBatchOpenChild")}` : ""}
            {item.last_error ? ` · ${item.last_error}` : ""}
        </li>)}</ul>
      </div>)}
    </>}
  </section>;
}
