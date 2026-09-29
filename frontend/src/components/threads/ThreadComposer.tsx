import React, { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { ModelDraftRef, Thread, ThreadTask } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import { PersonalRecipeChoice } from "../../threads/recipes";
import { ModelSelection } from "../../types/modelCatalog";
import { createThreadApi } from "../../threads/api";
import { ThreadCapabilities, WorkflowContextChoice } from "../../threads/types";
import WorkflowPreparation from "./WorkflowPreparation";
import SourcePicker from "../source/SourcePicker";

interface Props {
  api: ApiClient;
  ownerId?: string | null;
  documentId: string | null;
  initialTask?: ThreadTask;
  onSave: (documentIds: string[], intent: string, task: ThreadTask, modelDraft?: ModelDraftRef) => Promise<void>;
  initial?: { documentIds: string[]; intent: string; task: ThreadTask; modelDraft: ModelDraftRef };
  onGenerate: (thread: Thread, targetDocumentId: string, selection: ModelSelection, recipe: PersonalRecipeChoice | null,
    contextChoice?: WorkflowContextChoice, preparedSha?: string) => Promise<void>;
  savedThread?: Thread | null;
  busy: boolean;
  generationReady: boolean;
  workflow?: { recipe: PersonalRecipeChoice | null; pending: boolean; explicitExampleMax?: number | null };
  contextOptions?: ThreadCapabilities["context_options"];
}

export default function ThreadComposer({ api, ownerId = null, documentId, initialTask, onSave, onGenerate, savedThread, initial, busy, generationReady, workflow, contextOptions }: Props) {
  const { t } = useTranslation();
  const [documentIds, setDocumentIds] = useState<string[]>(initial?.documentIds ?? (documentId ? [documentId] : []));
  const [enteredDocumentId, setEnteredDocumentId] = useState("");
  const [intent, setIntent] = useState(initial?.intent ?? "");
  const [task, setTask] = useState<ThreadTask>(initial?.task ?? initialTask ?? (documentId ? "annotation" : "datamodel"));
  const [targetDocumentId, setTargetDocumentId] = useState("");
  useEffect(() => { if (documentId && !initial) setDocumentIds(ids => ids.includes(documentId) ? ids : [...ids, documentId]); }, [documentId, initial]);
  const target = useMemo(() => enteredDocumentId.trim(), [enteredDocumentId]);
  const savedIds = useMemo(() => savedThread?.documents.map(document => document.document_id) ?? [], [savedThread?.documents]);
  useEffect(() => { if (savedIds.length && !savedIds.includes(targetDocumentId)) setTargetDocumentId(savedIds[0]); }, [savedIds, targetDocumentId]);
  const addDocument = () => { if (target && !documentIds.includes(target) && documentIds.length < 20) setDocumentIds(ids => [...ids, target]); setEnteredDocumentId(""); };
  return <section className="threads-composer" aria-label={t("threads.newThread")}>
    <div className="threads-section-heading"><h2>{savedThread ? t("threads.generateAction") : t("threads.newThread")}</h2></div>
    {initial?.modelDraft && <p className="threads-notice">{t("threads.tryExtractionDraftNotice", {
      thread: initial.modelDraft.model_thread_id, revision: initial.modelDraft.draft_revision,
    })}</p>}
    {!savedThread && !initial && <div className="threads-purpose" role="group" aria-label={t("threads.purpose")}>
      <AppButton variant={task === "annotation" ? "primary" : "secondary"} aria-pressed={task === "annotation"}
        onClick={() => setTask("annotation")}>{t("threads.recordWork")}</AppButton>
      <AppButton variant={task === "datamodel" ? "primary" : "secondary"} aria-pressed={task === "datamodel"}
        onClick={() => setTask("datamodel")}>{t("threads.datamodelDiscussion")}</AppButton>
      <AppButton variant={task === "extraction" ? "primary" : "secondary"} aria-pressed={task === "extraction"}
        onClick={() => setTask("extraction")}>{t("threads.extractionTask")}</AppButton>
    </div>}
    {!savedThread && <><SourcePicker label={t("threads.chooseRecord")} disabled={busy || documentIds.length >= 20}
      excludeIds={documentIds} onSelect={record => setDocumentIds(ids => [...ids, record.document_id])} />
      <details><summary>{t("threads.exactRecordId")}</summary>
        <label className={FORM_LABEL_CLASS} htmlFor="threads-document">{t("threads.documentId")}</label>
        <div className="threads-actions"><input id="threads-document" className={FORM_CONTROL_CLASS} value={enteredDocumentId}
          onChange={event => setEnteredDocumentId(event.target.value)} disabled={busy || documentIds.length >= 20}
          onKeyDown={event => { if (event.key === "Enter") { event.preventDefault(); addDocument(); } }} />
          <AppButton disabled={busy || !target || documentIds.includes(target) || documentIds.length >= 20} onClick={addDocument}>{t("threads.addRecord")}</AppButton></div>
      </details>
      <div className="threads-chips">{documentIds.map(id => <span key={id} className="threads-chip">{id}
        <button type="button" aria-label={t("threads.removeRecord", { id })} onClick={() => setDocumentIds(ids => ids.filter(value => value !== id))}>×</button>
      </span>)}</div></>}
    {!savedThread && <><label className={FORM_LABEL_CLASS} htmlFor="threads-intent">{t("threads.intent")}</label>
    <textarea id="threads-intent" className={FORM_CONTROL_CLASS} rows={5} maxLength={16000}
      value={intent} onChange={event => setIntent(event.target.value)} disabled={busy || Boolean(savedThread)}
      placeholder={t("threads.intentPlaceholder")} /></>}
    <div className="threads-actions">
      {!savedThread && <AppButton variant="primary" disabled={busy || ((task === "annotation" || task === "extraction") && documentIds.length === 0) || !intent.trim()}
        onClick={() => initial?.modelDraft ? onSave(documentIds, intent.trim(), task, initial.modelDraft) :
          onSave(documentIds, intent.trim(), task)}>{t("threads.saveIntent")}</AppButton>}
    </div>
    {savedThread?.task === "annotation" && <div className="threads-generation">
      <p className="threads-hint">{t("threads.generationNotice")}</p>
      <label className={FORM_LABEL_CLASS} htmlFor="threads-target">{t("threads.generationTarget")}</label>
      <select id="threads-target" className={FORM_SELECT_CLASS} value={targetDocumentId} onChange={event => setTargetDocumentId(event.target.value)}>
        {savedIds.map(id => <option key={id} value={id}>{id}</option>)}
      </select>
      {!generationReady && <p className="threads-notice">{t("threads.generationUnavailable")}</p>}
      {generationReady && workflow && <WorkflowPreparation api={api} useCase="ner" ownerId={ownerId} selectId="threads-model"
        buttonLabel={t("threads.generateNow")} busy={busy} disabled={workflow.pending}
        contextOptions={contextOptions} explicitExampleMax={workflow.explicitExampleMax}
        requestKey={JSON.stringify([savedThread._id, savedThread.revision, targetDocumentId,
          workflow.recipe, workflow.pending, workflow.explicitExampleMax])}
        onPreview={(selection, choice) => createThreadApi(api).annotationPreview(savedThread._id, {
          expected_revision: savedThread.revision, target_document_id: targetDocumentId, selection,
          ...(workflow.recipe ? { personal_prompt: workflow.recipe } : {}),
          ...(choice ? { context_choice: choice } : {}),
        })}
        onRun={(selection, choice, hash) => onGenerate(savedThread, targetDocumentId, selection,
          workflow.recipe, choice, hash)} />}
    </div>}
  </section>;
}
