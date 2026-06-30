import React from "react";
import type { ModelCatalogEntry } from "../../types/modelCatalog";
import DialogSection from "../ui/DialogSection";
import LoadingIndicator from "../ui/LoadingIndicator";
import OntologyUserInputField from "../ui/OntologyUserInputField";
import ProgressBar from "../ui/ProgressBar";
import StatusMessage from "../ui/StatusMessage";
import {
  FORM_CONTROL_CLASS,
  FORM_ERROR_TEXT_CLASS,
  FORM_HELP_TEXT_CLASS,
  FORM_LABEL_CLASS,
  FORM_LABEL_WITH_SPACING_CLASS,
  FORM_SELECT_CLASS,
} from "../ui/formStyles";

interface ContextCapabilities {
  can_use_full_ontology: boolean;
  estimated_ontology_tokens: number;
  estimated_prompt_tokens?: number | null;
  effective_prompt_tokens?: number | null;
  threshold_tokens: number;
  context_window_tokens: number | null;
  prompt_token_report?: Record<string, unknown>;
  prompt_estimate_error?: string | null;
  context_exceeded?: boolean;
  show_overflow_warning?: boolean;
  overflow_warning_message?: string | null;
}

interface OntologyGenerationFormProps {
  t: (key: string, options?: Record<string, unknown>) => string;
  regestId: string;
  currentAnnotationVersion?: string;
  includeAnnotations: boolean;
  onIncludeAnnotationsChange: (value: boolean) => void;
  selectedModel: string;
  onSelectedModelChange: (value: string) => void;
  modelOptions: ModelCatalogEntry[];
  modelsLoading: boolean;
  modelsError: string | null;
  isGenerating: boolean;
  result: { success: boolean; message: string } | null;
  contextMode: "rag" | "full_ontology";
  onContextModeChange: (value: "rag" | "full_ontology") => void;
  contextCapabilitiesLoading: boolean;
  promptPreviewLoading: boolean;
  contextCapabilitiesError: string | null;
  contextCapabilities: ContextCapabilities | null;
  useOnlyExistingOntologyTerms: boolean;
  onUseOnlyExistingOntologyTermsChange: (value: boolean) => void;
  allowTextInterpretation: boolean;
  onAllowTextInterpretationChange: (value: boolean) => void;
  selectedOntologyVersion: string;
  onSelectedOntologyVersionChange: (value: string) => void;
  availableOntologyVersions: string[];
  tagsLoading: boolean;
  tagsError: string | null;
  minExampleVersion: string;
  onMinExampleVersionChange: (value: string) => void;
  userPrompt: string;
  onUserPromptChange: (value: string) => void;
  progress: number;
  progressStep: string;
}

const getContextFallbackReport = (capabilities: ContextCapabilities | null) => {
  const report = capabilities?.prompt_token_report;
  if (!report || typeof report !== "object") {
    return null;
  }
  const stage1 = (report as { stage1?: unknown }).stage1;
  if (!stage1 || typeof stage1 !== "object") {
    return null;
  }
  const fallback = (stage1 as { contextFallback?: unknown }).contextFallback;
  if (!fallback || typeof fallback !== "object") {
    return null;
  }
  const typed = fallback as {
    did_fallback?: unknown;
    applied?: unknown;
    dropped?: unknown;
    reference_original_tokens?: unknown;
    reference_final_tokens?: unknown;
    examples_original_tokens?: unknown;
    examples_final_tokens?: unknown;
    final_context_tokens?: unknown;
    limit_tokens?: unknown;
  };
  return typed.did_fallback ? typed : null;
};

const formatFallbackList = (value: unknown) =>
  Array.isArray(value) ? value.map((item) => String(item)).join(", ") : "";

const formatFallbackNumber = (value: unknown) =>
  typeof value === "number" ? value.toLocaleString() : "?";

export default function OntologyGenerationForm({
  t,
  regestId,
  currentAnnotationVersion,
  includeAnnotations,
  onIncludeAnnotationsChange,
  selectedModel,
  onSelectedModelChange,
  modelOptions,
  modelsLoading,
  modelsError,
  isGenerating,
  result,
  contextMode,
  onContextModeChange,
  contextCapabilitiesLoading,
  promptPreviewLoading,
  contextCapabilitiesError,
  contextCapabilities,
  useOnlyExistingOntologyTerms,
  onUseOnlyExistingOntologyTermsChange,
  allowTextInterpretation,
  onAllowTextInterpretationChange,
  selectedOntologyVersion,
  onSelectedOntologyVersionChange,
  availableOntologyVersions,
  tagsLoading,
  tagsError,
  minExampleVersion,
  onMinExampleVersionChange,
  userPrompt,
  onUserPromptChange,
  progress,
  progressStep,
}: OntologyGenerationFormProps) {
  const contextFallbackReport = getContextFallbackReport(contextCapabilities);

  return (
    <>
      <DialogSection title={t("ontologyGen.explanation")}>
        {includeAnnotations && !currentAnnotationVersion ? (
          <StatusMessage tone="error" title={t("ontologyGen.validation.noAnnotationTitle")}>
            {t("ontologyGen.validation.noAnnotationBody")}
          </StatusMessage>
        ) : null}
      </DialogSection>

      <div>
        <label className={FORM_LABEL_CLASS}>{t("ontologyGen.regestId")}</label>
        <div className="app-readonly-field">{regestId}</div>
      </div>

      <div>
        <label htmlFor="model-select" className={FORM_LABEL_WITH_SPACING_CLASS}>
          {t("ontologyGen.model")}
        </label>
        <select
          id="model-select"
          value={selectedModel}
          onChange={(event) => onSelectedModelChange(event.target.value)}
          disabled={isGenerating || !!result?.success || modelsLoading || modelOptions.length === 0}
          className={FORM_SELECT_CLASS}
        >
          {modelOptions.map((model) => (
            <option key={model.input_name} value={model.input_name}>
              {model.display_name}
            </option>
          ))}
        </select>
        {modelsLoading ? <p className={FORM_HELP_TEXT_CLASS}>{t("ontologyGen.loadingModels")}</p> : null}
        {!modelsLoading && modelsError ? <p className={FORM_ERROR_TEXT_CLASS}>{modelsError}</p> : null}
      </div>

      <div className="app-card-muted p-3">
        <label className="app-toggle-label">
          <input
            type="checkbox"
            checked={contextMode === "full_ontology"}
            onChange={(event) => onContextModeChange(event.target.checked ? "full_ontology" : "rag")}
            disabled={isGenerating || !!result?.success}
            className="app-checkbox"
          />
          {t("ontologyGen.fullContextToggle")}
        </label>
        <p className={FORM_HELP_TEXT_CLASS}>{t("ontologyGen.fullContextHint")}</p>
        {contextCapabilitiesLoading ? (
          <p className={FORM_HELP_TEXT_CLASS}>{t("ontologyGen.loadingContextCapabilities")}</p>
        ) : null}
        {!contextCapabilitiesLoading && contextCapabilitiesError ? (
          <p className={FORM_ERROR_TEXT_CLASS}>{contextCapabilitiesError}</p>
        ) : null}
        {contextCapabilities ? (
          <div className={FORM_HELP_TEXT_CLASS}>
            <p>
              {t("ontologyGen.contextEstimate", {
                estimated: contextCapabilities.estimated_ontology_tokens.toLocaleString(),
                threshold: contextCapabilities.threshold_tokens.toLocaleString(),
                window: contextCapabilities.context_window_tokens
                  ? contextCapabilities.context_window_tokens.toLocaleString()
                  : t("ontologyGen.fallbackThreshold"),
              })}
            </p>
            {typeof contextCapabilities.estimated_prompt_tokens === "number" ? (
              <p>
                {t("ontologyGen.promptContextEstimate", {
                  estimated: contextCapabilities.estimated_prompt_tokens.toLocaleString(),
                })}
              </p>
            ) : promptPreviewLoading ? (
              <p>{t("ontologyGen.promptContextEstimateLoading")}</p>
            ) : contextCapabilities.prompt_estimate_error ? (
              <p>
                {t("ontologyGen.promptContextEstimateFailed", {
                  reason: contextCapabilities.prompt_estimate_error,
                })}
              </p>
            ) : null}
            {typeof contextCapabilities.effective_prompt_tokens === "number" &&
            typeof contextCapabilities.estimated_prompt_tokens === "number" &&
            contextCapabilities.effective_prompt_tokens !== contextCapabilities.estimated_prompt_tokens ? (
              <p>
                {t("ontologyGen.effectivePromptContextEstimate", {
                  estimated: contextCapabilities.effective_prompt_tokens.toLocaleString(),
                })}
              </p>
            ) : null}
            {contextFallbackReport ? (
              <details className="mt-2 border-t border-current/10 pt-2">
                <summary className="cursor-pointer select-none font-medium">
                  {t("ontologyGen.contextFallback.detailsSummary")}
                </summary>
                <div className="mt-2 space-y-1">
                  <p>{t("ontologyGen.contextFallback.message")}</p>
                  {formatFallbackList(contextFallbackReport.applied) ? (
                    <p>
                      {t("ontologyGen.contextFallback.applied", {
                        actions: formatFallbackList(contextFallbackReport.applied),
                      })}
                    </p>
                  ) : null}
                  {formatFallbackList(contextFallbackReport.dropped) ? (
                    <p>
                      {t("ontologyGen.contextFallback.dropped", {
                        items: formatFallbackList(contextFallbackReport.dropped),
                      })}
                    </p>
                  ) : null}
                  <p>
                    {t("ontologyGen.contextFallback.tokens", {
                      refBefore: formatFallbackNumber(contextFallbackReport.reference_original_tokens),
                      refAfter: formatFallbackNumber(contextFallbackReport.reference_final_tokens),
                      examplesBefore: formatFallbackNumber(contextFallbackReport.examples_original_tokens),
                      examplesAfter: formatFallbackNumber(contextFallbackReport.examples_final_tokens),
                      contextAfter: formatFallbackNumber(contextFallbackReport.final_context_tokens),
                      limit: formatFallbackNumber(contextFallbackReport.limit_tokens),
                    })}
                  </p>
                </div>
              </details>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="app-card-muted p-3">
        <label className="app-toggle-label">
          <input
            type="checkbox"
            checked={includeAnnotations}
            onChange={(event) => onIncludeAnnotationsChange(event.target.checked)}
            disabled={isGenerating || !!result?.success}
            className="app-checkbox"
          />
          {t("ontologyGen.includeAnnotations")}
        </label>
        <p className={FORM_HELP_TEXT_CLASS}>{t("ontologyGen.includeAnnotationsHint")}</p>
      </div>

      <div className="app-card-muted p-3">
        <label className="app-toggle-label">
          <input
            type="checkbox"
            checked={useOnlyExistingOntologyTerms}
            onChange={(event) => onUseOnlyExistingOntologyTermsChange(event.target.checked)}
            disabled={isGenerating || !!result?.success}
            className="app-checkbox"
          />
          {t("ontologyGen.onlyExistingTerms")}
        </label>
        <p className={FORM_HELP_TEXT_CLASS}>{t("ontologyGen.onlyExistingTermsHint")}</p>
      </div>

      <div className="app-card-muted p-3">
        <label className="app-toggle-label">
          <input
            type="checkbox"
            checked={allowTextInterpretation}
            onChange={(event) => onAllowTextInterpretationChange(event.target.checked)}
            disabled={isGenerating || !!result?.success}
            className="app-checkbox"
          />
          {t("ontologyGen.allowTextInterpretation")}
        </label>
        <p className={FORM_HELP_TEXT_CLASS}>{t("ontologyGen.allowTextInterpretationHint")}</p>
      </div>

      {contextMode === "full_ontology" &&
      contextCapabilities &&
      (contextCapabilities.show_overflow_warning ||
        contextCapabilities.context_exceeded ||
        !contextCapabilities.can_use_full_ontology ||
        !!contextCapabilities.overflow_warning_message) ? (
        <StatusMessage tone="warning">
          <>
            {contextCapabilities.overflow_warning_message ? (
              <p className="text-xs">{contextCapabilities.overflow_warning_message}</p>
            ) : null}
            {!contextCapabilities.can_use_full_ontology ? (
              <p className="mt-1 text-xs">{t("ontologyGen.warningContextSize")}</p>
            ) : null}
          </>
        </StatusMessage>
      ) : null}

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label htmlFor="ontology-version-select" className={FORM_LABEL_WITH_SPACING_CLASS}>
            {t("ontologyGen.ontologyVersion")}
          </label>
          <select
            id="ontology-version-select"
            value={selectedOntologyVersion}
            onChange={(event) => onSelectedOntologyVersionChange(event.target.value)}
            disabled={isGenerating || !!result?.success || tagsLoading}
            className={FORM_SELECT_CLASS}
          >
            {availableOntologyVersions.length === 0 ? (
              <option value="">{t("ontologyGen.noVersion")}</option>
            ) : null}
            {availableOntologyVersions.map((version) => (
              <option key={`ontology-version-${version}`} value={version}>
                {version}
              </option>
            ))}
          </select>
            {!tagsLoading && tagsError ? <p className={FORM_ERROR_TEXT_CLASS}>{tagsError}</p> : null}
          <p className={FORM_HELP_TEXT_CLASS}>{t("ontologyGen.ontologyVersionHint")}</p>
        </div>

        <div>
          <label htmlFor="min-version-input" className={FORM_LABEL_WITH_SPACING_CLASS}>
            {t("ontologyGen.minExampleVersion")}
          </label>
          <input
            id="min-version-input"
            type="text"
            value={minExampleVersion}
            onChange={(event) => onMinExampleVersionChange(event.target.value)}
            disabled={isGenerating || !!result?.success}
            placeholder={t("ontologyGen.minExamplePlaceholder")}
            className={FORM_CONTROL_CLASS}
          />
          <p className={FORM_HELP_TEXT_CLASS}>{t("ontologyGen.minExampleHint")}</p>
        </div>
      </div>

      <OntologyUserInputField
        id="user-prompt"
        label={t("ontologyGen.userPrompt")}
        required
        value={userPrompt}
        onChange={onUserPromptChange}
        disabled={isGenerating || !!result?.success}
        placeholder={t("ontologyGen.userPromptPlaceholder")}
        hint={t("ontologyGen.userPromptHint")}
      />

      {isGenerating && !result ? (
        <div className="mt-4">
          <div className="mb-2 flex items-center justify-between">
            <LoadingIndicator
              label={progressStep || t("ontologyGen.progress.starting")}
              className="justify-start py-0 [&>span]:font-medium"
            />
            <span className="app-text-muted text-sm font-medium">{Math.round(progress)}%</span>
          </div>
          <ProgressBar value={progress} />
        </div>
      ) : null}

      {result ? (
        <StatusMessage
          tone={result.success ? "success" : "error"}
          title={result.success ? t("ontologyGen.result.success") : t("ontologyGen.result.error")}
        >
          {result.message}
        </StatusMessage>
      ) : null}
    </>
  );
}
