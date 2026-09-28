import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { ModelSelection } from "../../types/modelCatalog";
import { ThreadCapabilities, WorkflowContextChoice, WorkflowPreview } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import GenerationModelPicker from "./GenerationModelPicker";
import SelectedCQEvidence from "./SelectedCQEvidence";

const exampleReasonKeys: Record<string, string> = {
  no_accepted_examples_requested: "workflowExampleNotRequested",
  accepted_example_task_unconfigured: "workflowExampleTaskUnconfigured",
  configured_index_missing: "workflowExampleIndexMissing",
  missing_index: "workflowExampleIndexMissing",
  no_accepted_examples: "workflowNoAcceptedExamples",
  no_current_accepted_examples: "workflowNoCurrentExamples",
  no_candidate_vectors: "workflowNoSimilarExamples",
};

interface Props {
  api: ApiClient;
  ownerId: string | null;
  useCase: "ner" | "ontology";
  selectId: string;
  buttonLabel: string;
  busy: boolean;
  disabled: boolean;
  requestKey: string;
  contextOptions?: ThreadCapabilities["context_options"];
  onPreview: (selection: ModelSelection, choice?: WorkflowContextChoice) => Promise<WorkflowPreview>;
  onRun: (selection: ModelSelection, choice: WorkflowContextChoice | undefined, preparedSha: string) => Promise<void>;
}

export default function WorkflowPreparation({ api, ownerId, useCase, selectId, buttonLabel, busy, disabled,
  requestKey, contextOptions, onPreview, onRun }: Props) {
  const { t } = useTranslation();
  const [choice, setChoice] = useState<WorkflowContextChoice | undefined>(() => contextOptions ? {
    knowledge_mode: contextOptions.default_knowledge_mode,
    example_count: contextOptions.default_example_count,
    interpretation_allowed: useCase === "ontology" && contextOptions.interpretation_allowed ?
      contextOptions.default_interpretation_allowed : null,
  } : undefined);
  useEffect(() => {
    if (!contextOptions) return;
    setChoice(previous => previous ?? {
      knowledge_mode: contextOptions.default_knowledge_mode,
      example_count: contextOptions.default_example_count,
      interpretation_allowed: useCase === "ontology" && contextOptions.interpretation_allowed ?
        contextOptions.default_interpretation_allowed : null,
    });
  }, [contextOptions, useCase]);
  const [prepared, setPrepared] = useState<{ key: string; requestKey: string; preview: WorkflowPreview } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const serial = useRef(0);
  const currentKey = useRef("");
  currentKey.current = JSON.stringify([requestKey, choice]);
  const invalidate = () => { serial.current += 1; setPrepared(null); setError(null); setLoading(false); };
  useEffect(() => { invalidate(); return () => { serial.current += 1; }; }, [requestKey]);
  const changeChoice = (next: WorkflowContextChoice) => { invalidate(); setChoice(next); };
  const keyFor = (selection: ModelSelection) => JSON.stringify([currentKey.current, selection]);
  const preview = async (selection: ModelSelection) => {
    const key = keyFor(selection);
    const attempt = ++serial.current;
    setLoading(true); setError(null); setPrepared(null);
    try {
      const result = await onPreview(selection, choice);
      if (serial.current === attempt && key === keyFor(selection)) setPrepared({ key, requestKey: currentKey.current, preview: result });
    } catch (cause) {
      if (serial.current === attempt) setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    } finally { if (serial.current === attempt) setLoading(false); }
  };
  const run = async (selection: ModelSelection) => {
    const current = prepared?.key === keyFor(selection) ? prepared.preview : null;
    if (!current) return;
    await onRun(selection, choice, current.prepared_input_sha256);
  };
  const exampleReason = prepared?.preview.example_selection_reason;
  const exampleNote = exampleReason && !["selected", "accepted_similarity", "disabled_by_context_choice"].includes(exampleReason) ?
    Array.from(new Set(exampleReason.split(";").map(reason => reason.trim())))
      .map(reason => t(`threads.${exampleReasonKeys[reason] ?? "workflowExampleUnavailable"}`)).join(" · ") : null;
  return <div className="threads-generation">
    {contextOptions && <details className="threads-model-detail">
      <summary>{t("threads.workflowContext")}</summary>
      <label htmlFor={`${selectId}-context-mode`}>{t("threads.workflowKnowledgeMode")}</label>
      <select id={`${selectId}-context-mode`} className={FORM_SELECT_CLASS} value={choice?.knowledge_mode ?? contextOptions.default_knowledge_mode}
        disabled={busy || loading} onChange={event => changeChoice({ ...choice!, knowledge_mode: event.target.value as "full" | "ranked" })}>
        {contextOptions.knowledge_modes.map(mode => <option key={mode} value={mode}>{t(`threads.workflowKnowledge.${mode}`)}</option>)}
      </select>
      <label htmlFor={`${selectId}-examples`}>{t("threads.workflowExamples")}</label>
      <input id={`${selectId}-examples`} className={FORM_CONTROL_CLASS} type="number" min={0}
        max={contextOptions.max_example_count} value={choice?.example_count ?? ""}
        placeholder={t("threads.workflowExamplesAutomatic")}
        disabled={busy || loading} onChange={event => changeChoice({ ...choice!,
          example_count: event.target.value === "" ? null : Math.max(0,
            Math.min(contextOptions.max_example_count, Number(event.target.value))) })} />
      {useCase === "ontology" && contextOptions.interpretation_allowed && <label><input type="checkbox" checked={Boolean(choice?.interpretation_allowed)}
        disabled={busy || loading} onChange={event => changeChoice({ ...choice!, interpretation_allowed: event.target.checked })} />
        {t("threads.workflowInterpretation")}</label>}
      {useCase === "ontology" && contextOptions.schema_term_modes?.includes("existing_only") &&
        <label><input type="checkbox" checked={choice?.schema_term_mode === "existing_only"}
          disabled={busy || loading} onChange={event => changeChoice({ ...choice!,
            schema_term_mode: event.target.checked ? "existing_only" : "extend_owned" })} />
          {t("threads.workflowExistingTermsOnly")}</label>}
    </details>}
    <GenerationModelPicker api={api} useCase={useCase} allowPersonal ownerId={ownerId} selectId={selectId}
      buttonLabel={buttonLabel} busy={busy} previewBusy={loading} previewDisabled={disabled}
      disabled={disabled || !prepared || prepared.requestKey !== currentKey.current}
      onSelectionChange={invalidate} onPreview={preview} onGenerate={run} />
    {error && <p role="alert" className="threads-error">{error}</p>}
    {loading && <p role="status">{t("threads.previewLoading")}</p>}
    {prepared && <details className="threads-model-detail" open>
      <summary>{t("threads.workflowPrepared", { count: prepared.preview.stages.length })}</summary>
      <p>{t("threads.workflowPromptPin", { id: prepared.preview.prompt.set_id,
        revision: String(prepared.preview.prompt.source.commit_sha ?? "").slice(0, 8) })}</p>
      <p>{t("threads.workflowSources")}: {prepared.preview.sources.map(source => source.document_id).join(", ")}</p>
      <p>{t("threads.workflowExamplesSelected")}: {prepared.preview.examples.map(source => source.document_id).join(", ") || "0"}</p>
      {prepared.preview.selected_cqs && <SelectedCQEvidence selection={prepared.preview.selected_cqs} />}
      {exampleNote && <p className="threads-hint">{exampleNote}</p>}
      {prepared.preview.stages.map(stage => <details className="threads-model-detail" key={`${stage.stage_id}:${stage.source_id ?? ""}`}>
        <summary>{stage.stage_id}{stage.source_id ? ` · ${stage.source_id}` : ""} · {stage.status === "ready" ?
          t("threads.workflowReadyStage") : t("threads.workflowPendingStage")}</summary>
        {stage.estimated_request_tokens != null && <p>{t("threads.workflowRequestTokens", { count: stage.estimated_request_tokens })}</p>}
        {stage.estimated_request_tokens == null && stage.estimated_prompt_tokens != null &&
          <p>{t("threads.workflowTokens", { count: stage.estimated_prompt_tokens })}</p>}
        {stage.inputs && Object.keys(stage.inputs).length > 0 && <p className="threads-hint">
          {Object.entries(stage.inputs).map(([port, producer]) => `${port} ← ${producer}`).join(" · ")}</p>}
        {stage.tools?.length ? <p className="threads-hint">{t("threads.recipeTools")}: {stage.tools.join(", ")}</p> : null}
        {stage.messages?.map((message, index) => <details key={index}><summary>{message.role}</summary><pre>{message.content}</pre></details>)}
        {stage.sources?.map(source => <details key={source.source_id}><summary>{source.source_id} ·
          {source.estimated_request_tokens != null ? t("threads.workflowRequestTokens", { count: source.estimated_request_tokens }) :
            t("threads.workflowTokens", { count: source.estimated_prompt_tokens })}</summary>
          {source.messages.map((message, index) => <details key={index}><summary>{message.role}</summary>
            <pre>{message.content}</pre></details>)}
        </details>)}
        {stage.status === "awaiting_output" && <p className="threads-hint">{t("threads.workflowLaterStage")}</p>}
      </details>)}
      <AppButton size="sm" onClick={() => setPrepared(null)}>{t("threads.closePreview")}</AppButton>
    </details>}
  </div>;
}
