import React from "react";
import { ModelCatalogEntry, modelOptionKey } from "../../types/modelCatalog";
import AppButton from "../ui/AppButton";
import LoadingIndicator from "../ui/LoadingIndicator";
import ProgressBar from "../ui/ProgressBar";
import StatusMessage from "../ui/StatusMessage";
import ModelProviderNotice from "../ui/ModelProviderNotice";
import {
  FORM_CONTROL_CLASS,
  FORM_ERROR_TEXT_CLASS,
  FORM_HELP_TEXT_CLASS,
  FORM_LABEL_CLASS,
  FORM_LABEL_WITH_SPACING_CLASS,
  FORM_SELECT_CLASS,
} from "../ui/formStyles";

interface TagOption {
  name: string;
}

type NerCreationMode = "generate" | "copy";

interface CopySourceOption {
  version: string;
  created_at?: string | null;
  header_entity_count: number;
  subentry_entity_count: number;
}

interface NerGenerationFormProps {
  t: (key: string, options?: Record<string, unknown>) => string;
  regestId: string;
  creationMode: NerCreationMode;
  onCreationModeChange: (mode: NerCreationMode) => void;
  selectedModel: string;
  modelOptions: ModelCatalogEntry[];
  onModelChange: (value: string) => void;
  modelSelectDisabled: boolean;
  modelsLoading: boolean;
  modelsError: string | null;
  unavailableModelProviders: string[];
  selectedGuidelineVersion: string;
  onGuidelineVersionChange: (value: string) => void;
  tags: TagOption[];
  guidelineSelectDisabled: boolean;
  tagsLoading: boolean;
  guidelineVersionsError: string | null;
  minVersion: string;
  onMinVersionChange: (value: string) => void;
  topN: number;
  onTopNChange: (value: number) => void;
  exampleLimit: number;
  onExampleLimitChange: (value: number) => void;
  copySources: CopySourceOption[];
  selectedCopySourceVersion: string;
  onCopySourceVersionChange: (value: string) => void;
  copySourcesLoading: boolean;
  copySourcesError: string | null;
  inputsDisabled: boolean;
  isGenerating: boolean;
  isCopying: boolean;
  result: { success: boolean; message: string } | null;
  progress: number;
  progressStep: string;
}

export default function NerGenerationForm({
  t,
  regestId,
  creationMode,
  onCreationModeChange,
  selectedModel,
  modelOptions,
  onModelChange,
  modelSelectDisabled,
  modelsLoading,
  modelsError,
  unavailableModelProviders,
  selectedGuidelineVersion,
  onGuidelineVersionChange,
  tags,
  guidelineSelectDisabled,
  tagsLoading,
  guidelineVersionsError,
  minVersion,
  onMinVersionChange,
  topN,
  onTopNChange,
  exampleLimit,
  onExampleLimitChange,
  copySources,
  selectedCopySourceVersion,
  onCopySourceVersionChange,
  copySourcesLoading,
  copySourcesError,
  inputsDisabled,
  isGenerating,
  isCopying,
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
        <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("ner.creationMode")}</span>
        <div className="flex flex-wrap gap-2">
          <AppButton
            type="button"
            onClick={() => onCreationModeChange("generate")}
            disabled={inputsDisabled}
            variant={creationMode === "generate" ? "primary" : "secondary"}
          >
            {t("ner.modeGenerate")}
          </AppButton>
          <AppButton
            type="button"
            onClick={() => onCreationModeChange("copy")}
            disabled={inputsDisabled}
            variant={creationMode === "copy" ? "primary" : "secondary"}
          >
            {t("ner.modeCopy")}
          </AppButton>
        </div>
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
        {!tagsLoading && guidelineVersionsError ? (
          <p className={FORM_ERROR_TEXT_CLASS}>{guidelineVersionsError}</p>
        ) : null}
        {!tagsLoading && !guidelineVersionsError && tags.length === 0 ? (
          <p className={FORM_HELP_TEXT_CLASS}>{t("ner.noAvailableGuidelineVersions")}</p>
        ) : null}
      </div>

      {creationMode === "generate" ? (
        <>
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
                  <option key={modelOptionKey(model)} value={modelOptionKey(model)}>
                    {model.display_name} ({model.provider})
                  </option>
                ))}
              </select>
            </div>
            {modelsLoading ? <p className={FORM_HELP_TEXT_CLASS}>{t("ner.loadingModels")}</p> : null}
            {!modelsLoading && modelsError ? <p className={FORM_ERROR_TEXT_CLASS}>{modelsError}</p> : null}
            <ModelProviderNotice providers={unavailableModelProviders} />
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
        </>
      ) : (
        <div>
          <label htmlFor="copy-source-version" className={FORM_LABEL_WITH_SPACING_CLASS}>
            {t("ner.sourceVersion")}
          </label>
          <select
            id="copy-source-version"
            value={selectedCopySourceVersion}
            onChange={(event) => onCopySourceVersionChange(event.target.value)}
            disabled={inputsDisabled || copySourcesLoading || copySources.length === 0}
            className={FORM_CONTROL_CLASS}
          >
            <option value="">{t("ner.chooseSourceVersion")}</option>
            {copySources.map((source) => {
              const versionLabel = source.version.startsWith("v")
                ? source.version
                : `v${source.version}`;
              const entityCount = source.header_entity_count + source.subentry_entity_count;
              return (
                <option key={source.version} value={source.version}>
                  {t("ner.sourceVersionOption", {
                    version: versionLabel,
                    count: entityCount,
                  })}
                </option>
              );
            })}
          </select>
          {copySourcesLoading ? <p className={FORM_HELP_TEXT_CLASS}>{t("ner.loadingCopySources")}</p> : null}
          {!copySourcesLoading && copySourcesError ? (
            <p className={FORM_ERROR_TEXT_CLASS}>{copySourcesError}</p>
          ) : null}
          {!copySourcesLoading && !copySourcesError && copySources.length === 0 ? (
            <p className={FORM_HELP_TEXT_CLASS}>{t("ner.noCopySources")}</p>
          ) : null}
        </div>
      )}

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

      {isCopying && !result ? (
        <LoadingIndicator
          label={t("ner.copying")}
          className="justify-start py-0 [&>span]:font-medium"
        />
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
