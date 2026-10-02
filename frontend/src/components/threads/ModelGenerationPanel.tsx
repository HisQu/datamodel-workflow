import React, { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { CQDecisionBody, SavedArtifactCandidate, SavedArtifactSelector, Thread, ThreadItem } from "../../threads/types";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import { PersonalRecipeChoice, RecipeSet, savedInputAliases } from "../../threads/recipes";
import { ModelSelection } from "../../types/modelCatalog";
import { createThreadApi, ModelRunRequest } from "../../threads/api";
import { ThreadCapabilities, WorkflowContextChoice } from "../../threads/types";
import WorkflowPreparation from "./WorkflowPreparation";
import SavedArtifactPicker from "./SavedArtifactPicker";

interface Props {
  api: ApiClient;
  ownerId?: string | null;
  thread: Thread;
  items: ThreadItem[];
  ready: boolean;
  reasons: string[];
  busy: boolean;
  onRun: (request: ModelRunRequest) => Promise<void>;
  workflow: { recipe: PersonalRecipeChoice | null; pending: boolean; explicitExampleMax?: number | null;
    activeRecipe: RecipeSet | null };
  contextOptions?: ThreadCapabilities["context_options"];
}

export default function ModelGenerationPanel({ api, ownerId = null, thread, items, ready, reasons, busy, onRun, workflow, contextOptions }: Props) {
  const { t } = useTranslation();
  const [selectedIds, setSelectedIds] = useState<string[]>(() => thread.documents.map(document => document.document_id));
  const [cqDecisionId, setCQDecisionId] = useState("");
  const [selectedArtifacts, setSelectedArtifacts] = useState<Record<string, SavedArtifactCandidate>>({});
  const activeRecipe = workflow.activeRecipe;
  const recipeIdentity = JSON.stringify([ownerId, thread.project_id, thread.branch, workflow.recipe,
    activeRecipe?.external_inputs, activeRecipe?.stages, activeRecipe?.id]);
  useEffect(() => setSelectedArtifacts({}), [thread._id, recipeIdentity]);
  const requiredAliases = useMemo(() => {
    const used = savedInputAliases(activeRecipe?.stages ?? []);
    return Object.entries(activeRecipe?.external_inputs ?? {}).filter(([alias]) => used.has(alias));
  }, [activeRecipe]);
  const artifactInputs = Object.fromEntries(requiredAliases.flatMap(([alias]) => selectedArtifacts[alias] ?
    [[alias, selectedArtifacts[alias].selector]] : [])) as Record<string, SavedArtifactSelector>;
  const missingArtifact = requiredAliases.some(([alias]) => !artifactInputs[alias]);
  const linkedIds = useMemo(() => thread.documents.map(document => document.document_id), [thread.documents]);
  useEffect(() => setSelectedIds(ids => ids.filter(id => linkedIds.includes(id))), [linkedIds]);
  const ordered = useMemo(() => [...items].sort((a, b) => a.sequence - b.sequence), [items]);
  const latestMessage = [...ordered].reverse().find(
    (item): item is Extract<ThreadItem, { type: "user_message" }> => item.type === "user_message");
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

  const buildRequest = (selection: ModelSelection, choice?: WorkflowContextChoice, hash?: string): ModelRunRequest => ({
    expected_revision: thread.revision, selection, document_ids: selectedIds, intent_item_id: latestMessage!.item_id,
    ...(priorDraftId ? { prior_draft_item_id: priorDraftId } : {}),
    ...(workflow.recipe ? { personal_prompt: workflow.recipe } : {}),
    ...(choice ? { context_choice: choice } : {}),
    ...(hash ? { expected_prepared_sha256: hash } : {}),
    ...(cqDecisionId ? { cq_decision_item_id: cqDecisionId } : {}),
    ...(requiredAliases.length ? { artifact_inputs: artifactInputs } : {}),
  });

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
          if (item.type !== "cq_decision") return null;
          const decision: CQDecisionBody = item.body;
          const recordedDate = item.created_at ? new Date(item.created_at) : null;
          const date = recordedDate && !Number.isNaN(recordedDate.getTime()) ?
            recordedDate.toLocaleDateString() : null;
          return <option key={item.item_id} value={item.item_id} disabled={!(decision.result.questions ?? []).length}>
            {t(date ? "threads.cqRunOption" : "threads.cqRunOptionUndated", {
              count: (decision.result.questions ?? []).length, date, reason: decision.request.reason })}
          </option>;
        })}
      </select>
      <p className="threads-hint">{t("threads.cqRunRecipeHint")}</p>
    </div>}
    {!!requiredAliases.length && <div className="threads-cq-generation-choice">
      <h4>{t("threads.savedInputs")}</h4>
      {requiredAliases.map(([alias, kind]) => <SavedArtifactPicker key={`${thread._id}:${recipeIdentity}:${alias}`}
        api={api} thread={thread} alias={alias} kind={kind} busy={busy}
        value={selectedArtifacts[alias] ?? null}
        onChange={candidate => setSelectedArtifacts(previous => {
          const next = { ...previous };
          if (candidate) next[alias] = candidate;
          else delete next[alias];
          return next;
        })} />)}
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
        disabled={workflow.pending || needsCorrection || missingArtifact || !latestMessage || !selectedIds.length ||
          !activeRecipe}
        contextOptions={contextOptions} explicitExampleMax={workflow.explicitExampleMax}
        requestKey={JSON.stringify([thread._id, thread.revision, priorDraftId, latestMessage?.item_id, selectedIds, cqDecisionId,
          workflow.recipe, workflow.pending, workflow.explicitExampleMax, recipeIdentity, artifactInputs])}
        onPreview={(selection, choice) => createThreadApi(api).modelPreview(thread._id, buildRequest(selection, choice))}
        onRun={(selection, choice, hash) => onRun(buildRequest(selection, choice, hash))} />
    </>}
  </section>;
}
