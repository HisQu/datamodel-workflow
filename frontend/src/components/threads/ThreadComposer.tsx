import React, { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { useModelCatalog } from "../../hooks/useModelCatalog";
import { Thread } from "../../threads/types";
import { modelOptionKey } from "../../types/modelCatalog";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";

interface Props {
  api: ApiClient;
  documentId: string | null;
  branch: string;
  onSave: (documentIds: string[], intent: string, task: "annotation" | "datamodel") => Promise<void>;
  onGenerate: (thread: Thread, targetDocumentId: string, selection: { provider: string; model: string }) => Promise<void>;
  savedThread?: Thread | null;
  savedIntent?: string;
  busy: boolean;
  generationReady: boolean;
}

function GenerationPicker({ api, onGenerate, busy }: {
  api: ApiClient;
  onGenerate: (selection: { provider: string; model: string }) => Promise<void>;
  busy: boolean;
}) {
  const { t } = useTranslation();
  const catalog = useModelCatalog({
    api, useCase: "ner", noModelsError: t("threads.noModels"),
    loadFailedError: t("threads.modelsFailed"),
  });
  const reloadCatalog = catalog.reload;
  useEffect(() => { void reloadCatalog(); }, [reloadCatalog]);
  return <div className="threads-generation-picker">
    <label className={FORM_LABEL_CLASS} htmlFor="threads-model">{t("threads.model")}</label>
    <select id="threads-model" className={FORM_SELECT_CLASS} value={catalog.selectedModel}
      onChange={event => catalog.setSelectedModel(event.target.value)} disabled={busy || catalog.loading}>
      <option value="">{t("threads.chooseModel")}</option>
      {catalog.models.map(model => <option key={modelOptionKey(model)} value={modelOptionKey(model)}>
        {model.display_name} ({model.provider})
      </option>)}
    </select>
    {catalog.error && <p role="alert" className="threads-error">{catalog.error}</p>}
    <AppButton variant="primary" disabled={busy || !catalog.selectedEntry}
      onClick={() => catalog.selectedEntry && onGenerate({ provider: catalog.selectedEntry.provider, model: catalog.selectedEntry.provider_model_id })}>
      {t("threads.generateNow")}
    </AppButton>
  </div>;
}

export default function ThreadComposer({ api, documentId, branch, onSave, onGenerate, savedThread, savedIntent = "", busy, generationReady }: Props) {
  const { t } = useTranslation();
  const [documentIds, setDocumentIds] = useState<string[]>(documentId ? [documentId] : []);
  const [enteredDocumentId, setEnteredDocumentId] = useState("");
  const [intent, setIntent] = useState(savedIntent);
  const [task, setTask] = useState<"annotation" | "datamodel">(documentId ? "annotation" : "datamodel");
  const [targetDocumentId, setTargetDocumentId] = useState("");
  useEffect(() => { if (documentId) setDocumentIds(ids => ids.includes(documentId) ? ids : [...ids, documentId]); }, [documentId]);
  useEffect(() => { if (savedThread) setIntent(savedIntent); }, [savedThread, savedIntent]);
  const target = useMemo(() => enteredDocumentId.trim(), [enteredDocumentId]);
  const savedIds = useMemo(() => savedThread?.documents.map(document => document.document_id) ?? [], [savedThread?.documents]);
  useEffect(() => { if (savedIds.length && !savedIds.includes(targetDocumentId)) setTargetDocumentId(savedIds[0]); }, [savedIds, targetDocumentId]);
  const addDocument = () => { if (target && !documentIds.includes(target) && documentIds.length < 20) setDocumentIds(ids => [...ids, target]); setEnteredDocumentId(""); };
  return <section className="threads-composer" aria-label={t("threads.newThread")}>
    <div className="threads-section-heading"><h2>{savedThread ? t("threads.generateAction") : t("threads.newThread")}</h2>
      <span>{branch}</span></div>
    {!savedThread && <div className="threads-purpose" role="group" aria-label={t("threads.purpose")}>
      <AppButton variant={task === "annotation" ? "primary" : "secondary"} aria-pressed={task === "annotation"}
        onClick={() => setTask("annotation")}>{t("threads.recordWork")}</AppButton>
      <AppButton variant={task === "datamodel" ? "primary" : "secondary"} aria-pressed={task === "datamodel"}
        onClick={() => setTask("datamodel")}>{t("threads.datamodelDiscussion")}</AppButton>
    </div>}
    {!savedThread && <><label className={FORM_LABEL_CLASS} htmlFor="threads-document">{t("threads.documentId")}</label>
      <div className="threads-actions"><input id="threads-document" className={FORM_CONTROL_CLASS} value={enteredDocumentId}
        onChange={event => setEnteredDocumentId(event.target.value)} disabled={busy || documentIds.length >= 20}
        onKeyDown={event => { if (event.key === "Enter") { event.preventDefault(); addDocument(); } }} />
        <AppButton disabled={busy || !target || documentIds.includes(target) || documentIds.length >= 20} onClick={addDocument}>{t("threads.addRecord")}</AppButton></div>
      <div className="threads-chips">{documentIds.map(id => <span key={id} className="threads-chip">{id}
        <button type="button" aria-label={t("threads.removeRecord", { id })} onClick={() => setDocumentIds(ids => ids.filter(value => value !== id))}>×</button>
      </span>)}</div></>}
    {!savedThread && <><label className={FORM_LABEL_CLASS} htmlFor="threads-intent">{t("threads.intent")}</label>
    <textarea id="threads-intent" className={FORM_CONTROL_CLASS} rows={5} maxLength={16000}
      value={intent} onChange={event => setIntent(event.target.value)} disabled={busy || Boolean(savedThread)}
      placeholder={t("threads.intentPlaceholder")} /></>}
    <div className="threads-actions">
      {!savedThread && <AppButton variant="primary" disabled={busy || (task === "annotation" && documentIds.length === 0) || !intent.trim()}
        onClick={() => onSave(documentIds, intent.trim(), task)}>{t("threads.saveIntent")}</AppButton>}
    </div>
    {savedThread?.task === "annotation" && <div className="threads-generation">
      <p className="threads-hint">{t("threads.generationNotice")}</p>
      <label className={FORM_LABEL_CLASS} htmlFor="threads-target">{t("threads.generationTarget")}</label>
      <select id="threads-target" className={FORM_SELECT_CLASS} value={targetDocumentId} onChange={event => setTargetDocumentId(event.target.value)}>
        {savedIds.map(id => <option key={id} value={id}>{id}</option>)}
      </select>
      {!generationReady && <p className="threads-notice">{t("threads.generationUnavailable")}</p>}
      {generationReady && <GenerationPicker api={api} busy={busy} onGenerate={selection => onGenerate(savedThread!, targetDocumentId, selection)} />}
    </div>}
    {savedThread?.task === "datamodel" && <p className="threads-hint">{t("threads.modellingUnavailable")}</p>}
  </section>;
}
