import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { createThreadApi } from "../../threads/api";
import { DatamodelBatchPreview, ThreadBatch, ThreadCapabilities, WorkflowContextChoice } from "../../threads/types";
import { ApiClient } from "../../api/client";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import GenerationModelPicker from "./GenerationModelPicker";
import ThreadStatusBadge from "./ThreadStatusBadge";
import { ModelSelection } from "../../types/modelCatalog";
import { PersonalRecipeChoice } from "../../threads/recipes";
import SourcePicker from "../source/SourcePicker";
import RecipeControl from "./RecipeControl";
import { WorkflowPreparationCore } from "./WorkflowPreparation";
import WorkflowPreviewDetails from "./WorkflowPreviewDetails";

interface Props {
  api: ApiClient;
  ownerId?: string | null;
  branch: string;
  ready: boolean;
  datamodelReady?: boolean;
  datamodelReasons?: string[];
  maxBatchDocuments?: number;
  contextOptions?: ThreadCapabilities["context_options"];
  onOpenThread: (threadId: string) => void;
  expanded: boolean;
  onExpandedChange: (expanded: boolean) => void;
}

export function splitBatchDocuments(input: string): string[] {
  return input.split(/[\n,;]+/).map(value => value.trim()).filter(Boolean);
}

export function parseBatchDocuments(input: string, limit: number): string[] {
  const ids = splitBatchDocuments(input);
  if (limit < 1 || ids.length < 1 || ids.length > limit || new Set(ids).size !== ids.length) {
    throw new Error(`Enter 1–${limit} distinct document IDs.`);
  }
  return ids;
}

export default function ThreadBatchPanel({ api, ownerId = null, branch, ready, datamodelReady = false,
  datamodelReasons = [], maxBatchDocuments, contextOptions, onOpenThread, expanded, onExpandedChange }: Props) {
  const { t } = useTranslation();
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const [documents, setDocuments] = useState("");
  const [intent, setIntent] = useState("");
  const [task, setTask] = useState<"annotation" | "datamodel">("annotation");
  const [recipe, setRecipe] = useState<PersonalRecipeChoice | null>(null);
  const [recipePending, setRecipePending] = useState(false);
  const [explicitExampleMax, setExplicitExampleMax] = useState<number | null>(null);
  const [completedCohorts, setCompletedCohorts] = useState(0);
  const [batches, setBatches] = useState<ThreadBatch[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const pending = useRef<{ id: string; request: string } | null>(null);
  const requestSerial = useRef(0);
  const submitSerial = useRef(0);
  const scopeKey = JSON.stringify([ownerId, branch]);
  const currentScope = useRef(scopeKey);
  currentScope.current = scopeKey;
  const limit = maxBatchDocuments ?? 0;
  const enteredIds = splitBatchDocuments(documents);
  let selectedIds: string[] = [];
  let documentError: string | null = null;
  try { selectedIds = parseBatchDocuments(documents, limit); }
  catch (cause) { if (documents.trim()) documentError = cause instanceof Error ? cause.message : String(cause); }
  const addSelected = (documentId: string) => {
    if (limit < 1 || enteredIds.length >= limit || enteredIds.includes(documentId)) return false;
    setDocuments(value => `${value.trimEnd()}${value.trim() ? "\n" : ""}${documentId}`);
    setError(null);
    return true;
  };
  const load = useCallback(async () => {
    const serial = ++requestSerial.current;
    const requestedScope = JSON.stringify([ownerId, branch]);
    try {
      const result = await threadApi.batches(branch);
      if (serial === requestSerial.current && currentScope.current === requestedScope) {
        setBatches(result); setError(null);
      }
    } catch (cause) {
      if (serial === requestSerial.current && currentScope.current === requestedScope)
        setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    }
  }, [threadApi, ownerId, branch, t]);
  useEffect(() => { setDocuments(""); setIntent(""); pending.current = null; }, [ownerId]);
  useEffect(() => { submitSerial.current += 1; setBusy(false);
    requestSerial.current += 1; pending.current = null;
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
  const start = async (selection: ModelSelection, choice?: WorkflowContextChoice, preparedSha?: string) => {
    const submittedScope = scopeKey;
    const serial = ++submitSerial.current;
    try {
      const document_ids = parseBatchDocuments(documents, limit);
      const batchTask = task;
      if (batchTask === "datamodel" && !preparedSha) throw new Error(t("threads.previewRequired"));
      const request = JSON.stringify([ownerId, branch, batchTask, document_ids, intent.trim(), selection,
        recipe, choice, preparedSha]);
      if (pending.current?.request !== request) pending.current = {
        id: `batch_${crypto.randomUUID().replace(/-/g, "")}`, request,
      };
      setBusy(true); setError(null);
      const id = pending.current.id;
      await threadApi.startBatch({ batch_id: id, branch, task: batchTask,
        document_ids, intent: intent.trim(), selection,
        ...(batchTask === "datamodel" ? { ...(recipe ? { personal_prompt: recipe } : {}),
          ...(choice ? { context_choice: choice } : {}), expected_prepared_sha256: preparedSha } : {}) });
      if (serial === submitSerial.current && currentScope.current === submittedScope) {
        if (pending.current?.id === id) pending.current = null;
        if (batchTask === "datamodel") setCompletedCohorts(count => count + 1);
        await load();
      }
    } catch (cause) {
      if (serial === submitSerial.current && currentScope.current === submittedScope)
        setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    } finally { if (serial === submitSerial.current && currentScope.current === submittedScope) setBusy(false); }
  };
  const title = task === "datamodel" ? "threads.cohortTitle" : "threads.batchTitle";
  return <section className="threads-batch-panel" aria-label={t(title)}>
    <div className="threads-section-heading"><h2>{t(title)}</h2>
      <AppButton size="sm" onClick={() => onExpandedChange(!expanded)} aria-expanded={expanded}>{expanded ? t("threads.batchHide") : t("threads.batchShow")}</AppButton>
    </div>
    {expanded && <>
      <div className="threads-purpose" role="group" aria-label={t("threads.batchPurpose")}>
        <AppButton variant={task === "annotation" ? "primary" : "secondary"} aria-pressed={task === "annotation"}
          onClick={() => setTask("annotation")}>{t("threads.batchAnnotation")}</AppButton>
        <AppButton variant={task === "datamodel" ? "primary" : "secondary"} aria-pressed={task === "datamodel"}
          onClick={() => setTask("datamodel")}>{t("threads.cohortTitle")}</AppButton>
      </div>
      <p className="threads-hint">{t(task === "datamodel" ? "threads.cohortHelp" : "threads.batchHelp",
        { count: limit })}</p>
      <SourcePicker label={t("threads.chooseRecord")} disabled={busy || limit < 1 || enteredIds.length >= limit}
        excludeIds={enteredIds}
        onSelect={record => addSelected(record.document_id)} />
      <label className={FORM_LABEL_CLASS} htmlFor="threads-batch-documents">{t("threads.batchDocuments")}</label>
      <textarea id="threads-batch-documents" className={FORM_CONTROL_CLASS} rows={2} value={documents}
        onChange={event => setDocuments(event.target.value)} disabled={busy} />
      {limit < 1 && <p className="threads-notice">{t("threads.batchLimitUnavailable")}</p>}
      {limit > 0 && documentError && <p className="threads-hint">{t("threads.batchDocumentLimit", { count: limit })}</p>}
      <label className={FORM_LABEL_CLASS} htmlFor="threads-batch-intent">{t("threads.intent")}</label>
      <textarea id="threads-batch-intent" className={FORM_CONTROL_CLASS} rows={3} maxLength={16000}
        value={intent} onChange={event => setIntent(event.target.value)} disabled={busy} />
      {task === "annotation" && !ready &&
        <p className="threads-notice">{t("threads.generationUnavailable")}</p>}
      {task === "datamodel" && <>
        <RecipeControl api={api} task="datamodel" ownerId={ownerId} branch={branch} busy={busy}
          onChoiceChange={setRecipe} onPendingChange={setRecipePending}
          onExampleCountChange={setExplicitExampleMax} />
        {!datamodelReady && <div className="threads-notice"><p>{t("threads.modellingUnavailable")}</p>
          {datamodelReasons.length > 0 && <ul>{datamodelReasons.map(reason => <li key={reason}>
            {t(`threads.modelReason.${reason}`, { defaultValue: reason })}</li>)}</ul>}</div>}
        {datamodelReady && <WorkflowPreparationCore<DatamodelBatchPreview> api={api} ownerId={ownerId}
          useCase="ontology" selectId="threads-batch-model" buttonLabel={t("threads.cohortStart")}
          busy={busy} disabled={recipePending || !selectedIds.length || !intent.trim() || limit < 1}
          contextOptions={contextOptions} explicitExampleMax={explicitExampleMax}
          requestKey={JSON.stringify([ownerId, branch, documents, intent, recipe, recipePending,
            explicitExampleMax, completedCohorts])}
          onPreview={(selection, choice) => threadApi.previewBatch({ branch, task: "datamodel",
            document_ids: parseBatchDocuments(documents, limit), intent: intent.trim(), selection,
            ...(recipe ? { personal_prompt: recipe } : {}), ...(choice ? { context_choice: choice } : {}) })}
          onRun={start} renderPreview={(preview, close) => <details className="threads-model-detail" open>
            <summary>{t("threads.cohortPreview", { count: preview.items.length })}</summary>
            {preview.items.map(item => <details key={item.document_id} className="threads-batch-result">
              <summary>{item.document_id}</summary>
              <WorkflowPreviewDetails preview={item.preview} onClose={close} />
            </details>)}
          </details>} />}
      </>}
      {task === "annotation" && ready &&
        <GenerationModelPicker api={api} useCase="ner" allowPersonal ownerId={ownerId} selectId="threads-batch-model"
        buttonLabel={t("threads.batchStart")} busy={busy}
        disabled={!selectedIds.length || !intent.trim() || limit < 1} onGenerate={start} />}
      {error && <p role="alert" className="threads-error">{error}</p>}
      <div className="threads-section-heading"><h3>{t("threads.batchRecent")}</h3>
        <AppButton size="sm" onClick={() => void load()}>{t("threads.batchRefresh")}</AppButton></div>
      {batches.length === 0 && <p className="threads-hint">{t("threads.batchEmpty")}</p>}
      {batches.map(batch => <div key={batch.batch_id} className="threads-batch-result">
        <strong>{batch.batch_id}</strong> · {t(batch.task === "extraction" ? "threads.draftBatchTitle" :
          batch.task === "datamodel" ? "threads.cohortTitle" : "threads.batchTitle")} · {batch.finished}/{batch.total} {t("threads.batchFinished")}
        <ul>{batch.items.map(item => <li key={item.thread_id}>
          <AppButton size="sm" onClick={() => onOpenThread(item.thread_id)}>
            {batch.task === "datamodel" && item.pending_stage_review ?
              t("threads.cohortReviewLink", { id: item.document_id, stage: item.pending_stage_review.stage_id }) :
              item.document_id}</AppButton> · <ThreadStatusBadge status={item.status} task={batch.task} compact />
            {batch.task === "extraction" ? ` · ${t(item.draft_item_id ? "threads.draftBatchReview" : "threads.draftBatchOpenChild")}` : ""}
            {item.last_error ? ` · ${item.last_error}` : ""}
        </li>)}</ul>
      </div>)}
    </>}
  </section>;
}
