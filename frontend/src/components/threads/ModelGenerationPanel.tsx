import React, { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { Thread, ThreadItem } from "../../threads/types";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import GenerationModelPicker from "./GenerationModelPicker";

interface Props {
  api: ApiClient;
  thread: Thread;
  items: ThreadItem[];
  ready: boolean;
  reasons: string[];
  busy: boolean;
  onRun: (selection: { provider: string; model: string }, documentIds: string[], intentItemId: string, priorDraftItemId?: string) => Promise<void>;
}

export default function ModelGenerationPanel({ api, thread, items, ready, reasons, busy, onRun }: Props) {
  const { t } = useTranslation();
  const [selectedIds, setSelectedIds] = useState<string[]>(() => thread.documents.map(document => document.document_id));
  const linkedIds = useMemo(() => thread.documents.map(document => document.document_id), [thread.documents]);
  useEffect(() => setSelectedIds(ids => ids.filter(id => linkedIds.includes(id))), [linkedIds]);
  const ordered = useMemo(() => [...items].sort((a, b) => a.sequence - b.sequence), [items]);
  const latestMessage = [...ordered].reverse().find(item => item.type === "user_message");
  const currentDraft = ordered.find(item => item.type === "draft" && item.item_id === thread.current_draft?.item_id);
  const latestAttempt = [...ordered].reverse().find(item => item.type === "attempt");
  const correctionAnchor = currentDraft ?? latestAttempt;
  const needsCorrection = Boolean(correctionAnchor && (!latestMessage || latestMessage.sequence <= correctionAnchor.sequence));
  const priorDraftId = currentDraft?.item_id;
  const toggle = (id: string) => setSelectedIds(ids => ids.includes(id) ? ids.filter(value => value !== id) : [...ids, id]);

  return <section className="threads-generation" aria-label={t("threads.modelGeneration")}>
    <h3>{priorDraftId ? t("threads.reviseModel") : t("threads.modelGeneration")}</h3>
    <p className="threads-hint">{t("threads.modelRunNotice")}</p>
    {latestMessage && <p className="threads-effective-intent"><strong>{t(priorDraftId || latestAttempt ?
      "threads.effectiveCorrection" : "threads.effectiveMessage")}</strong> {latestMessage.body.text}</p>}
    {needsCorrection && <p className="threads-notice">{t("threads.saveCorrectionFirst")}</p>}
    <fieldset className="threads-source-selection"><legend>{t("threads.modelSources")}</legend>
      {linkedIds.map(id => <label key={id}><input className={FORM_CONTROL_CLASS} type="checkbox" checked={selectedIds.includes(id)}
        onChange={() => toggle(id)} disabled={busy} /> {id}</label>)}
    </fieldset>
    {!ready ? <div className="threads-notice"><p>{t("threads.modellingUnavailable")}</p>
      {reasons.length > 0 && <ul>{reasons.map(reason => <li key={reason}>
        {t(`threads.modelReason.${reason}`, { defaultValue: reason })}</li>)}</ul>}</div> : <>
      <GenerationModelPicker api={api} useCase="ontology" selectId="threads-model-design" busy={busy}
        buttonLabel={priorDraftId ? t("threads.reviseModel") : t("threads.generateModel")}
        disabled={needsCorrection || !latestMessage || !selectedIds.length}
        onGenerate={selection => latestMessage ? onRun(selection, selectedIds, latestMessage.item_id, priorDraftId) : Promise.resolve()} />
    </>}
  </section>;
}
