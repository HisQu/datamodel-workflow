import React, { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { CQDecisionBody, Thread, ThreadItem } from "../../threads/types";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import { PersonalRecipeChoice } from "../../threads/recipes";
import { ModelSelection } from "../../types/modelCatalog";
import { createThreadApi } from "../../threads/api";
import { ThreadCapabilities, WorkflowContextChoice } from "../../threads/types";
import WorkflowPreparation from "./WorkflowPreparation";

interface Props {
  api: ApiClient;
  ownerId?: string | null;
  thread: Thread;
  items: ThreadItem[];
  ready: boolean;
  reasons: string[];
  busy: boolean;
  onRun: (selection: ModelSelection, documentIds: string[], intentItemId: string,
    priorDraftItemId?: string, recipe?: PersonalRecipeChoice | null,
    contextChoice?: WorkflowContextChoice, preparedSha?: string, cqDecisionItemId?: string) => Promise<void>;
  workflow: { recipe: PersonalRecipeChoice | null; pending: boolean; explicitExampleMax?: number | null };
  contextOptions?: ThreadCapabilities["context_options"];
}

export default function ModelGenerationPanel({ api, ownerId = null, thread, items, ready, reasons, busy, onRun, workflow, contextOptions }: Props) {
  const { t } = useTranslation();
  const [selectedIds, setSelectedIds] = useState<string[]>(() => thread.documents.map(document => document.document_id));
  const [cqDecisionId, setCQDecisionId] = useState("");
  const linkedIds = useMemo(() => thread.documents.map(document => document.document_id), [thread.documents]);
  useEffect(() => setSelectedIds(ids => ids.filter(id => linkedIds.includes(id))), [linkedIds]);
  const ordered = useMemo(() => [...items].sort((a, b) => a.sequence - b.sequence), [items]);
  const latestMessage = [...ordered].reverse().find(item => item.type === "user_message");
  const currentDraft = ordered.find(item => item.type === "draft" && item.item_id === thread.current_draft?.item_id);
  const runLabel = currentDraft ? t("threads.runRevisedWorkflow") : t("threads.runWorkflow");
  const latestAttempt = [...ordered].reverse().find(item => item.type === "attempt");
  const decisions = [...ordered].reverse().filter(item => item.type === "cq_decision" &&
    Array.isArray((item.body as unknown as CQDecisionBody).result?.questions));
  const selectedDecision = decisions.find(item => item.item_id === cqDecisionId);
  const correctionAnchor = currentDraft ?? latestAttempt;
  const needsCorrection = Boolean(correctionAnchor &&
    (!latestMessage || latestMessage.sequence <= correctionAnchor.sequence) &&
    (!selectedDecision || selectedDecision.sequence <= correctionAnchor.sequence));
  const priorDraftId = currentDraft?.item_id;
  const toggle = (id: string) => setSelectedIds(ids => ids.includes(id) ? ids.filter(value => value !== id) : [...ids, id]);

  return <section className="threads-generation" aria-label={t("threads.runWorkflow")}>
    <h3>{runLabel}</h3>
    <p className="threads-hint">{t("threads.workflowRunNotice")}</p>
    {latestMessage && <p className="threads-effective-intent"><strong>{t(priorDraftId || latestAttempt ?
      "threads.effectiveCorrection" : "threads.effectiveMessage")}</strong> {latestMessage.body.text}</p>}
    {needsCorrection && <p className="threads-notice">{t("threads.saveCorrectionFirst")}</p>}
    {decisions.length > 0 && <div className="threads-cq-generation-choice">
      <label htmlFor="threads-run-cq-decision">{t("threads.cqRunSelection")}</label>
      <select id="threads-run-cq-decision" className={FORM_CONTROL_CLASS} value={cqDecisionId}
        disabled={busy} onChange={event => setCQDecisionId(event.target.value)}>
        <option value="">{t("threads.cqRunNoSelection")}</option>
        {decisions.map(item => {
          const decision = item.body as unknown as CQDecisionBody;
          return <option key={item.item_id} value={item.item_id} disabled={!decision.result.questions.length}>
            {t("threads.cqRunOption", { count: decision.result.questions.length,
              date: new Date(item.created_at).toLocaleDateString(), reason: decision.request.reason })}
          </option>;
        })}
      </select>
      <p className="threads-hint">{t("threads.cqRunRecipeHint")}</p>
    </div>}
    <fieldset className="threads-source-selection"><legend>{t("threads.modelSources")}</legend>
      {linkedIds.map(id => <label key={id}><input className={FORM_CONTROL_CLASS} type="checkbox" checked={selectedIds.includes(id)}
        onChange={() => toggle(id)} disabled={busy} /> {id}</label>)}
    </fieldset>
    {!ready ? <div className="threads-notice"><p>{t("threads.modellingUnavailable")}</p>
      {reasons.length > 0 && <ul>{reasons.map(reason => <li key={reason}>
        {t(`threads.modelReason.${reason}`, { defaultValue: reason })}</li>)}</ul>}</div> : <>
      <WorkflowPreparation api={api} useCase="ontology" ownerId={ownerId} selectId="threads-model-design" busy={busy}
        buttonLabel={runLabel}
        disabled={workflow.pending || needsCorrection || !latestMessage || !selectedIds.length}
        contextOptions={contextOptions} explicitExampleMax={workflow.explicitExampleMax}
        requestKey={JSON.stringify([thread._id, thread.revision, priorDraftId, latestMessage?.item_id, selectedIds, cqDecisionId,
          workflow.recipe, workflow.pending, workflow.explicitExampleMax])}
        onPreview={(selection, choice) => createThreadApi(api).modelPreview(thread._id, {
          expected_revision: thread.revision, selection, document_ids: selectedIds, intent_item_id: latestMessage!.item_id,
          ...(priorDraftId ? { prior_draft_item_id: priorDraftId } : {}),
          ...(workflow.recipe ? { personal_prompt: workflow.recipe } : {}),
          ...(choice ? { context_choice: choice } : {}),
          ...(cqDecisionId ? { cq_decision_item_id: cqDecisionId } : {}),
        })}
        onRun={(selection, choice, hash) => cqDecisionId ?
          onRun(selection, selectedIds, latestMessage!.item_id, priorDraftId, workflow.recipe, choice, hash, cqDecisionId) :
          onRun(selection, selectedIds, latestMessage!.item_id, priorDraftId, workflow.recipe, choice, hash)} />
    </>}
  </section>;
}
