import React from "react";
import { useTranslation } from "react-i18next";
import { WorkflowPreview } from "../../threads/types";
import AppButton from "../ui/AppButton";
import SelectedCQEvidence from "./SelectedCQEvidence";
import SelectedAnnotationEvidence from "./SelectedAnnotationEvidence";
import SelectedSavedArtifactEvidence from "./SelectedSavedArtifactEvidence";
import { briefDocumentRevision } from "../../types/documentRef";

const exampleReasonKeys: Record<string, string> = {
  no_accepted_examples_requested: "workflowExampleNotRequested",
  accepted_example_task_unconfigured: "workflowExampleTaskUnconfigured",
  configured_index_missing: "workflowExampleIndexMissing",
  missing_index: "workflowExampleIndexMissing",
  no_accepted_examples: "workflowNoAcceptedExamples",
  no_current_accepted_examples: "workflowNoCurrentExamples",
  no_candidate_vectors: "workflowNoSimilarExamples",
};

export default function WorkflowPreviewDetails({ preview, onClose }: {
  preview: WorkflowPreview; onClose: () => void;
}) {
  const { t } = useTranslation();
  const exampleNote = (reason: string | null) => reason &&
    !["selected", "accepted_similarity", "disabled_by_context_choice"].includes(reason) ?
    Array.from(new Set(reason.split(";").map(part => part.trim())))
      .map(part => t(`threads.${exampleReasonKeys[part] ?? "workflowExampleUnavailable"}`)).join(" · ") : null;
  const legacyExampleNote = exampleNote(preview.example_selection_reason);
  const promptSource = preview.prompt.source;
  return <details className="threads-model-detail" open>
      <summary>{t("threads.workflowPrepared", { count: preview.stages.length })}</summary>
      <p>{t("threads.workflowPromptPin", { id: preview.prompt.set_id,
        revision: String(preview.prompt.source.commit_sha ?? "").slice(0, 8) })}</p>
      <p>{t("threads.workflowSources")}: {preview.sources.map(source => source.document_id).join(", ")}</p>
      {!!preview.materials?.length && <p>{t("threads.workflowPinnedMaterials")}: {preview.materials.map(item =>
        `${item.alias} · ${item.document.document_id} ${briefDocumentRevision(item.document.revision)}`).join(", ")}</p>}
      {preview.example_groups ? preview.example_groups.map(group => {
        const note = exampleNote(group.selection_reason);
        return <div key={group.task}>
          <p>{t(`threads.workflowExampleTask.${group.task}`)}: {t("threads.workflowExampleGroupSummary", {
            actual: group.actual_count, requested: group.requested_count ?? "–" })}</p>
          {note && <p className="threads-hint">{note}</p>}
          {!!group.selection_warnings.length && <ul className="threads-hint">
            {group.selection_warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>}
        </div>;
      }) : <>
        <p>{t("threads.workflowExamplesSummary", { actual: preview.example_actual_count ?? preview.examples.length,
          requested: preview.example_requested_count ?? "–" })}</p>
        {legacyExampleNote && <p className="threads-hint">{legacyExampleNote}</p>}
        {!!preview.example_selection_warnings?.length && <ul className="threads-hint">
          {preview.example_selection_warnings.map((warning, index) => <li key={index}>{warning}</li>)}
        </ul>}
      </>}
      {preview.selected_cqs && <SelectedCQEvidence selection={preview.selected_cqs} />}
      {!!preview.selected_annotations?.length && <SelectedAnnotationEvidence annotations={preview.selected_annotations} />}
      {!!preview.selected_artifacts?.length && <SelectedSavedArtifactEvidence artifacts={preview.selected_artifacts} />}
      <details><summary>{t("threads.workflowExactProvenance")}</summary>
        <p>{t("threads.workflowExactPromptSource")}: <code className="break-all">
          {String(promptSource?.repository ?? "")} / {String(promptSource?.path ?? "")} @ {String(promptSource?.commit_sha ?? "")}</code></p>
        <p>{t("threads.workflowExactPromptHash")}: <code className="break-all">{preview.prompt.sha256}</code></p>
        {!!preview.materials?.length && <div><strong>{t("threads.workflowPinnedMaterials")}</strong>
          <ul>{preview.materials.map(item => <li key={item.alias}>
            {item.alias} · {item.document.document_id} · {t(`threads.workflowMaterialRole.${item.role}`)}
            <details><summary>{t("threads.workflowExactReference")}</summary>
              <code className="break-all">{JSON.stringify(item.document)}</code>
              <code className="block break-all">{item.source_id}</code>
            </details>
          </li>)}</ul></div>}
        {!preview.example_groups && !!preview.example_sources?.length && <div><strong>{t("threads.workflowAcceptedProvenance")}</strong>
          <ul>{preview.example_sources.map((item, index) => <li key={`${item.document.document_id}:${index}`}>
            {item.document.document_id} · {briefDocumentRevision(item.document.revision)}
            {item.accepted && ` · ${t("threads.workflowAcceptedRevision", { revision: item.accepted.operation_id })}`}
            <details><summary>{t("threads.workflowExactReference")}</summary>
              <code className="break-all">{JSON.stringify(item)}</code>
            </details>
          </li>)}</ul></div>}
        {!!preview.example_groups?.length && <div><strong>{t("threads.workflowAcceptedProvenance")}</strong>
          <ul>{preview.example_groups.map(group => <li key={group.task}>
            {t(`threads.workflowExampleTask.${group.task}`)}
            <ul>{group.example_sources.map((item, index) => <li key={`${item.document.document_id}:${index}`}>
              {item.document.document_id} · {briefDocumentRevision(item.document.revision)}
              {item.accepted && ` · ${t("threads.workflowAcceptedRevision", { revision: item.accepted.operation_id })}`}
              <details><summary>{t("threads.workflowExactReference")}</summary>
                <p>{t("threads.workflowExamplePrimary")}: <code className="break-all">{JSON.stringify(item.document)}</code></p>
                {!!item.evidence_documents?.length && <div><strong>{t("threads.workflowExampleEvidence")}</strong>
                  <ul>{item.evidence_documents.map((document, evidenceIndex) =>
                    <li key={`${document.document_id}:${evidenceIndex}`}><code className="break-all">{JSON.stringify(document)}</code></li>)}</ul>
                </div>}
                <p>{t("threads.workflowExampleAcceptance")}: <code className="break-all">{JSON.stringify(item.accepted)}</code></p>
                <p>{t("threads.workflowExampleOutputHash")}: <code className="break-all">{item.accepted_output_sha256}</code></p>
              </details>
            </li>)}</ul>
          </li>)}</ul></div>}
      </details>
      {preview.stages.map(stage => <details className="threads-model-detail" key={`${stage.stage_id}:${stage.source_id ?? ""}`}>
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
      <AppButton size="sm" onClick={() => onClose()}>{t("threads.closePreview")}</AppButton>
  </details>;
}
