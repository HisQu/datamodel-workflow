import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { ModelSelection } from "../../types/modelCatalog";
import { ThreadCapabilities, WorkflowContextChoice, WorkflowPreview } from "../../threads/types";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import GenerationModelPicker from "./GenerationModelPicker";
import WorkflowPreviewDetails from "./WorkflowPreviewDetails";

interface PreviewHash { prepared_input_sha256: string }

interface Props<T extends PreviewHash> {
  api: ApiClient;
  ownerId: string | null;
  useCase: "ner" | "ontology";
  selectId: string;
  buttonLabel: string;
  busy: boolean;
  disabled: boolean;
  requestKey: string;
  contextOptions?: ThreadCapabilities["context_options"];
  explicitExampleMax?: number | null;
  onPreview: (selection: ModelSelection, choice?: WorkflowContextChoice) => Promise<T>;
  onRun: (selection: ModelSelection, choice: WorkflowContextChoice | undefined, preparedSha: string) => Promise<void>;
  renderPreview: (preview: T, onClose: () => void) => React.ReactNode;
}

export function WorkflowPreparationCore<T extends PreviewHash>({ api, ownerId, useCase, selectId, buttonLabel, busy, disabled,
  requestKey, contextOptions, explicitExampleMax, onPreview, onRun, renderPreview }: Props<T>) {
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
  const [prepared, setPrepared] = useState<{ key: string; requestKey: string; preview: T } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const serial = useRef(0);
  const currentKey = useRef("");
  const effectiveChoice = explicitExampleMax && choice ? { ...choice, example_count: null } : choice;
  currentKey.current = JSON.stringify([requestKey, effectiveChoice]);
  const invalidate = () => { serial.current += 1; setPrepared(null); setError(null); setLoading(false); };
  useEffect(() => { invalidate(); return () => { serial.current += 1; }; }, [requestKey]);
  const changeChoice = (next: WorkflowContextChoice) => { invalidate(); setChoice(next); };
  const keyFor = (selection: ModelSelection) => JSON.stringify([currentKey.current, selection]);
  const preview = async (selection: ModelSelection) => {
    const key = keyFor(selection);
    const attempt = ++serial.current;
    setLoading(true); setError(null); setPrepared(null);
    try {
      const result = await onPreview(selection, effectiveChoice);
      if (serial.current === attempt && key === keyFor(selection)) setPrepared({ key, requestKey: currentKey.current, preview: result });
    } catch (cause) {
      if (serial.current === attempt) setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
    } finally { if (serial.current === attempt) setLoading(false); }
  };
  const run = async (selection: ModelSelection) => {
    const current = prepared?.key === keyFor(selection) ? prepared.preview : null;
    if (!current) return;
    await onRun(selection, effectiveChoice, current.prepared_input_sha256);
  };
  return <div className="threads-generation">
    {contextOptions && <details className="threads-model-detail">
      <summary>{t("threads.workflowContext")}</summary>
      <label htmlFor={`${selectId}-context-mode`}>{t("threads.workflowKnowledgeMode")}</label>
      <select id={`${selectId}-context-mode`} className={FORM_SELECT_CLASS} value={choice?.knowledge_mode ?? contextOptions.default_knowledge_mode}
        disabled={busy || loading} onChange={event => changeChoice({ ...choice!, knowledge_mode: event.target.value as "full" | "ranked" })}>
        {contextOptions.knowledge_modes.map(mode => <option key={mode} value={mode}>{t(`threads.workflowKnowledge.${mode}`)}</option>)}
      </select>
      {explicitExampleMax ? <p className="threads-hint">{t("threads.workflowExamplesInRecipe", { count: explicitExampleMax })}</p> : <>
      <label htmlFor={`${selectId}-examples`}>{t("threads.workflowExamples")}</label>
      <input id={`${selectId}-examples`} className={FORM_CONTROL_CLASS} type="number" min={0}
        max={contextOptions.max_example_count} value={choice?.example_count ?? ""}
        placeholder={t("threads.workflowExamplesAutomatic")}
        disabled={busy || loading} onChange={event => changeChoice({ ...choice!,
          example_count: event.target.value === "" ? null : Math.max(0,
            Math.min(contextOptions.max_example_count, Number(event.target.value))) })} /></>}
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
    {prepared && renderPreview(prepared.preview, () => setPrepared(null))}
  </div>;
}

export default function WorkflowPreparation(props: Omit<Props<WorkflowPreview>, "renderPreview">) {
  return <WorkflowPreparationCore {...props} renderPreview={(preview, onClose) =>
    <WorkflowPreviewDetails preview={preview} onClose={onClose} />} />;
}
