import React from "react";
import MissingApiKeyHint from "../auth/MissingApiKeyHint";
import LoadingIndicator from "../ui/LoadingIndicator";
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

interface ModelOption {
  input_name: string;
  display_name: string;
}

interface TagOption {
  name: string;
}

interface NerGenerationFormProps {
  t: (key: string, options?: Record<string, unknown>) => string;
  regestId: string;
  selectedModel: string;
  modelOptions: ModelOption[];
  onModelChange: (value: string) => void;
  modelSelectDisabled: boolean;
  modelsLoading: boolean;
  modelsError: string | null;
  selectedGuidelineVersion: string;
  onGuidelineVersionChange: (value: string) => void;
  tags: TagOption[];
  guidelineSelectDisabled: boolean;
  tagsLoading: boolean;
  minVersion: string;
  onMinVersionChange: (value: string) => void;
  topN: number;
  onTopNChange: (value: number) => void;
  exampleLimit: number;
  onExampleLimitChange: (value: number) => void;
  inputsDisabled: boolean;
  isGenerating: boolean;
  result: { success: boolean; message: string } | null;
  progress: number;
  progressStep: string;
}

export default function NerGenerationForm({
  t,
  regestId,
  selectedModel,
  modelOptions,
  onModelChange,
  modelSelectDisabled,
  modelsLoading,
  modelsError,
  selectedGuidelineVersion,
  onGuidelineVersionChange,
  tags,
  guidelineSelectDisabled,
  tagsLoading,
  minVersion,
  onMinVersionChange,
  topN,
  onTopNChange,
  exampleLimit,
  onExampleLimitChange,
  inputsDisabled,
  isGenerating,
  result,
  progress,
  progressStep,
}: NerGenerationFormProps) {
  return (
    <>
      <div>
        <label className={FORM_LABEL_CLASS}>{t("ner.regestId")}</label>
        <div className="app-readonly-field">
          {regestId}
        </div>
      </div>

      <div>
        <label htmlFor="model-select" className={FORM_LABEL_WITH_SPACING_CLASS}>
          {t("ner.model")}
        </label>
        <div className="relative">
          <select
            id="model-select"
            value={selectedModel}
            onChange={(event) => onModelChange(event.target.value)}
            disabled={modelSelectDisabled}
            className={FORM_SELECT_CLASS}
          >
            {modelOptions.map((model) => (
              <option key={model.input_name} value={model.input_name}>
                {model.display_name}
              </option>
            ))}
          </select>
        </div>
        {modelsLoading ? <p className={FORM_HELP_TEXT_CLASS}>{t("ner.loadingModels")}</p> : null}
        {!modelsLoading && modelsError ? <p className={FORM_ERROR_TEXT_CLASS}>{modelsError}</p> : null}
        <MissingApiKeyHint />
      </div>

      <div>
        <label htmlFor="guideline-select" className={FORM_LABEL_WITH_SPACING_CLASS}>
          {t("ner.guidelineVersion")}
        </label>
        <div className="relative">
          <select
            id="guideline-select"
            value={selectedGuidelineVersion}
            onChange={(event) => onGuidelineVersionChange(event.target.value)}
            disabled={guidelineSelectDisabled}
            className={FORM_SELECT_CLASS}
          >
            <option value="">{t("ner.chooseVersion")}</option>
            {tags.map((tag) => (
              <option key={tag.name} value={tag.name}>
                {tag.name.substring(1)}
              </option>
            ))}
          </select>
        </div>
        {tagsLoading ? <p className={FORM_HELP_TEXT_CLASS}>{t("ner.loadingVersions")}</p> : null}
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div>
          <label htmlFor="min-version" className={FORM_LABEL_CLASS}>
            {t("ner.minVersionOptional")}
          </label>
          <input
            id="min-version"
            type="text"
            value={minVersion}
            onChange={(event) => onMinVersionChange(event.target.value)}
            disabled={inputsDisabled}
            placeholder={t("ner.minVersionExample")}
            className={FORM_CONTROL_CLASS}
          />
        </div>

        <div>
          <label htmlFor="top-n" className={FORM_LABEL_CLASS}>
            {t("ner.topNExamples")}
          </label>
          <input
            id="top-n"
            type="number"
            min="1"
            max="20"
            value={topN}
            onChange={(event) => onTopNChange(parseInt(event.target.value, 10) || 5)}
            disabled={inputsDisabled}
            className={FORM_CONTROL_CLASS}
          />
        </div>

        <div>
          <label htmlFor="example-limit" className={FORM_LABEL_CLASS}>
            {t("ner.exampleLimit")}
          </label>
          <input
            id="example-limit"
            type="number"
            min="1"
            max="100"
            value={exampleLimit}
            onChange={(event) => onExampleLimitChange(parseInt(event.target.value, 10) || 10)}
            disabled={inputsDisabled}
            className={FORM_CONTROL_CLASS}
          />
        </div>
      </div>

      {isGenerating && !result ? (
        <div className="mt-4">
          <div className="mb-2 flex items-center justify-between">
            <LoadingIndicator
              label={progressStep || t("ner.progress.starting")}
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
          title={result.success ? t("ner.result.success") : t("ner.result.error")}
        >
          {result.message}
        </StatusMessage>
      ) : null}
    </>
  );
}
