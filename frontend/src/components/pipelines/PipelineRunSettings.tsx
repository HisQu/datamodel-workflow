import React from "react";
import type usePipelineRun from "../../pipeline/usePipelineRun";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import { ReferenceLink } from "./NodeInspector";
import type { Schema } from "../../pipeline/types";

export default function PipelineRunSettings({ run, canPrepare, onOpenThread, onOpenDocument, onOpenResult }: {
  run: ReturnType<typeof usePipelineRun>; canPrepare: boolean;
  onOpenThread: (id: string) => void; onOpenDocument?: (document: Schema["DocumentRef"]) => void;
  onOpenResult?: (reference: Schema["ArtifactRef"]) => void;
}) {
  return <section className="app-card p-4 pipeline-fields" aria-label="Run inputs">
    <div className="pipeline-run-settings">
      <label className="pipeline-field">Instruction<textarea className={FORM_CONTROL_CLASS} value={run.intent}
        onChange={event => run.setIntent(event.target.value)} /></label>
      <label className="pipeline-field">Document IDs<textarea className={FORM_CONTROL_CLASS} value={run.documents} disabled={!!run.contextReference}
        onChange={event => run.setDocuments(event.target.value)} /></label>
      <label className="pipeline-field">Model connection<select className={FORM_SELECT_CLASS} value={run.selectionKey}
        onChange={event => run.setSelectionKey(event.target.value)}>
        <option value="">{run.needsModel ? "Choose model connection" : "No model"}</option>
        {run.selectionKey && !run.models.data?.models.some(model => JSON.stringify(model.selection) === run.selectionKey) &&
          <option value={run.selectionKey} disabled>Recorded model unavailable</option>}
        {run.models.data?.models.map(model => <option key={`${model.connection_id}:${model.provider}:${model.provider_model_id}`}
          value={model.selection ? JSON.stringify(model.selection) : model.connection_id} disabled={!model.is_available || !model.selection}>
          {model.display_name} · {model.connection_label}{model.is_available ? "" : " (unavailable)"}
        </option>)}
      </select></label>
    </div>
    <label className="pipeline-field">Saved-result references<textarea className={FORM_CONTROL_CLASS} spellCheck={false} value={run.references}
      onChange={event => run.setReferences(event.target.value)} /></label>
    {run.resultSeed && <><ReferenceLink reference={run.resultSeed} onOpenThread={onOpenThread} onOpenResult={onOpenResult} />
      <label className="pipeline-field">Saved-result input<select className={FORM_SELECT_CLASS} value={run.resultAlias} onChange={event => run.setResultAlias(event.target.value)}>
        <option value="">Choose input</option>{run.compatibleAliases.map(alias => <option key={alias} value={alias}>{alias}</option>)}
      </select></label></>}
    {!run.resultSeed && run.contextReference && <ReferenceLink reference={run.contextReference} onOpenThread={onOpenThread} onOpenDocument={onOpenDocument} onOpenResult={onOpenResult} />}
    {run.authority && <><ReferenceLink reference={run.authority} onOpenThread={onOpenThread} onOpenResult={onOpenResult} />
      <AppButton size="xs" disabled={!Object.hasOwn(run.recipe?.external_inputs ?? {}, "model")} onClick={run.bindAuthority}>Bind selected model authority</AppButton></>}
    <label className="pipeline-toolbar"><input type="checkbox" checked={run.automation?.automatic_acceptance ?? false}
      onChange={event => run.setAutomation({ ...run.automation, automatic_acceptance: event.target.checked })} />Automatically accept fully valid results</label>
    <div className="pipeline-toolbar">
      <AppButton disabled={!canPrepare || !run.seedBound || run.busy || (run.needsModel && !run.selectedModel?.selection) || ["queued", "running", "paused"].includes(run.thread.data?.status ?? "")}
        onClick={run.previewInputs}>Preview frozen inputs</AppButton>
      <AppButton variant="primary" disabled={!canPrepare || run.busy || !run.preview} onClick={run.start}>Start exact preview</AppButton>
    </div>
    {run.error && <p className="app-error-text" role="alert">{run.error}</p>}
    {run.preview && <details open><summary>Frozen preview</summary>
      <code>{run.preview.prepared.input_sha256}</code>
      <p className="app-help-text">{run.preview.prepared.documents.length} documents · {run.preview.prepared.steps.length} steps</p>
      {run.preview.prepared.documents.map(source => <ReferenceLink key={source.source_id} reference={source.document}
        onOpenThread={onOpenThread} onOpenDocument={onOpenDocument} />)}
      {run.preview.prepared.preview_steps.map(step => <details key={step.step_id} open><summary>{step.step_id}: {step.mode}</summary>
        {step.status === "awaiting_output" && <p>Awaiting {step.awaiting_inputs?.join(", ")}</p>}
        {step.status === "no_model_call" && <p className="app-help-text">No model call</p>}
        {step.messages?.map((message, index) => <pre key={index}>{message.role}: {message.content}</pre>)}
      </details>)}
    </details>}
  </section>;
}
