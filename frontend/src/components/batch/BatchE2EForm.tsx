import React from "react";
import { ModelCatalogEntry, modelOptionKey } from "../../types/modelCatalog";
import OntologyUserInputField from "../ui/OntologyUserInputField";
import StatusMessage from "../ui/StatusMessage";
import ModelProviderNotice from "../ui/ModelProviderNotice";
import {
  FORM_CARD_SECTION_CLASS,
  FORM_CARD_TIGHT_CLASS,
  FORM_COMPACT_CONTROL_CLASS,
  FORM_CONTROL_CLASS,
  FORM_FIELD_CLASS,
  FORM_HELP_TEXT_CLASS,
  FORM_LABEL_CLASS,
  FORM_OPTION_HINT_CLASS,
  FORM_OPTION_ROW_CLASS,
  FORM_OPTION_ROW_TOP_CLASS,
  FORM_OPTION_TITLE_CLASS,
  FORM_SECTION_TITLE_CLASS,
} from "../ui/formStyles";

interface RuntimeEstimateDisplay {
  parallel: string;
  serial: string;
  workers: number;
}

interface BatchE2EFormProps {
  t: (key: string, options?: Record<string, unknown>) => string;
  resultsExportAction?: React.ReactNode;
  idsInput: string;
  onIdsInputChange: (value: string) => void;
  previewIdsCount: number;
  showLargeBatchWarning: boolean;
  batchWarningRegestThreshold: number;
  runtimeEstimate: RuntimeEstimateDisplay | null;
  includeAnnotations: boolean;
  onIncludeAnnotationsChange: (value: boolean) => void;
  recreateExistingData: boolean;
  onRecreateExistingDataChange: (value: boolean) => void;
  useOnlyExistingTerms: boolean;
  onUseOnlyExistingTermsChange: (value: boolean) => void;
  allowTextInterpretation: boolean;
  onAllowTextInterpretationChange: (value: boolean) => void;
  ontologyContextMode: "rag" | "full_ontology";
  onOntologyContextModeChange: (value: "rag" | "full_ontology") => void;
  persistDebugOutput: boolean;
  onPersistDebugOutputChange: (value: boolean) => void;
  parallelWorkers: number;
  onParallelWorkersChange: (value: number) => void;
  startDelayMs: number;
  onStartDelayMsChange: (value: number) => void;
  annotationModel: string;
  annotationModels: ModelCatalogEntry[];
  onAnnotationModelChange: (value: string) => void;
  annotationGuidelineVersion: string;
  onAnnotationGuidelineVersionChange: (value: string) => void;
  annotationMinVersion: string;
  onAnnotationMinVersionChange: (value: string) => void;
  annotationTopN: number;
  onAnnotationTopNChange: (value: number) => void;
  annotationExampleLimit: number;
  onAnnotationExampleLimitChange: (value: number) => void;
  ontologyModel: string;
  ontologyModels: ModelCatalogEntry[];
  onOntologyModelChange: (value: string) => void;
  ontologyRecordVersion: string;
  onOntologyRecordVersionChange: (value: string) => void;
  ontologyContextVersion: string;
  onOntologyContextVersionChange: (value: string) => void;
  ontologyMinExampleVersion: string;
  onOntologyMinExampleVersionChange: (value: string) => void;
  ontologyUserInput: string;
  onOntologyUserInputChange: (value: string) => void;
  availableAnnotationVersions: string[];
  availableOntologyVersions: string[];
  optionsError: string | null;
  unavailableModelProviders: string[];
  runError: string | null;
  isRunning: boolean;
  isLoadingOptions: boolean;
  plannedIdsCount: number;
  completedCount: number;
  activeRegestIds: string[];
}

export default function BatchE2EForm({
  t,
  resultsExportAction,
  idsInput,
  onIdsInputChange,
  previewIdsCount,
  showLargeBatchWarning,
  batchWarningRegestThreshold,
  runtimeEstimate,
  includeAnnotations,
  onIncludeAnnotationsChange,
  recreateExistingData,
  onRecreateExistingDataChange,
  useOnlyExistingTerms,
  onUseOnlyExistingTermsChange,
  allowTextInterpretation,
  onAllowTextInterpretationChange,
  ontologyContextMode,
  onOntologyContextModeChange,
  persistDebugOutput,
  onPersistDebugOutputChange,
  parallelWorkers,
  onParallelWorkersChange,
  startDelayMs,
  onStartDelayMsChange,
  annotationModel,
  annotationModels,
  onAnnotationModelChange,
  annotationGuidelineVersion,
  onAnnotationGuidelineVersionChange,
  annotationMinVersion,
  onAnnotationMinVersionChange,
  annotationTopN,
  onAnnotationTopNChange,
  annotationExampleLimit,
  onAnnotationExampleLimitChange,
  ontologyModel,
  ontologyModels,
  onOntologyModelChange,
  ontologyRecordVersion,
  onOntologyRecordVersionChange,
  ontologyContextVersion,
  onOntologyContextVersionChange,
  ontologyMinExampleVersion,
  onOntologyMinExampleVersionChange,
  ontologyUserInput,
  onOntologyUserInputChange,
  availableAnnotationVersions,
  availableOntologyVersions,
  optionsError,
  unavailableModelProviders,
  runError,
  isRunning,
  isLoadingOptions,
  plannedIdsCount,
  completedCount,
  activeRegestIds,
}: BatchE2EFormProps) {
  return (
    <>
      {resultsExportAction ? <div className="mb-4 flex justify-end">{resultsExportAction}</div> : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className={FORM_CARD_TIGHT_CLASS}>
          <h3 className={FORM_SECTION_TITLE_CLASS}>{t("batch.regestIds")}</h3>
          <textarea
            value={idsInput}
            onChange={(event) => onIdsInputChange(event.target.value)}
            placeholder={"10300077-10300078\n10600088"}
            className={`h-[178px] ${FORM_CONTROL_CLASS}`}
            disabled={isRunning}
          />
          <p className={FORM_HELP_TEXT_CLASS}>{t("batch.idsHint")}</p>
          {showLargeBatchWarning && runtimeEstimate ? (
            <StatusMessage tone="warning">
              <p className="font-semibold">
                {t("batch.warningTitle", {
                  count: previewIdsCount,
                  threshold: batchWarningRegestThreshold,
                })}
              </p>
              <p className="mt-1">
                {t("batch.warningRuntime", {
                  parallel: runtimeEstimate.parallel,
                  workers: runtimeEstimate.workers,
                  serial: runtimeEstimate.serial,
                })}
              </p>
              <p className="mt-1">{t("batch.warningCosts")}</p>
            </StatusMessage>
          ) : null}
        </section>

        <section className={FORM_CARD_TIGHT_CLASS}>
          <h3 className={FORM_SECTION_TITLE_CLASS}>{t("batch.options")}</h3>

          <label className={FORM_OPTION_ROW_TOP_CLASS}>
            <input
              type="checkbox"
              checked={includeAnnotations}
              onChange={(event) => onIncludeAnnotationsChange(event.target.checked)}
              disabled={isRunning}
              className="app-checkbox mt-1"
            />
            <span>
              <span className={FORM_OPTION_TITLE_CLASS}>{t("batch.includeAnnotations")}</span>
              <span className={FORM_OPTION_HINT_CLASS}>{t("batch.includeAnnotationsHint")}</span>
            </span>
          </label>

          <label className={FORM_OPTION_ROW_TOP_CLASS}>
            <input
              type="checkbox"
              checked={recreateExistingData}
              onChange={(event) => onRecreateExistingDataChange(event.target.checked)}
              disabled={isRunning}
              className="app-checkbox mt-1"
            />
            <span>
              <span className={FORM_OPTION_TITLE_CLASS}>{t("batch.recreate")}</span>
              <span className={FORM_OPTION_HINT_CLASS}>{t("batch.recreateHint")}</span>
            </span>
          </label>

          <label className={FORM_OPTION_ROW_CLASS}>
            <input
              type="checkbox"
              checked={useOnlyExistingTerms}
              onChange={(event) => onUseOnlyExistingTermsChange(event.target.checked)}
              disabled={isRunning}
              className="app-checkbox"
            />
            {t("batch.onlyExistingTerms")}
          </label>
          <label className={FORM_OPTION_ROW_CLASS}>
            <input
              type="checkbox"
              checked={allowTextInterpretation}
              onChange={(event) => onAllowTextInterpretationChange(event.target.checked)}
              disabled={isRunning}
              className="app-checkbox"
            />
            {t("batch.allowTextInterpretation")}
          </label>
          <label className={FORM_OPTION_ROW_CLASS}>
            <input
              type="checkbox"
              checked={ontologyContextMode === "full_ontology"}
              onChange={(event) =>
                onOntologyContextModeChange(event.target.checked ? "full_ontology" : "rag")
              }
              disabled={isRunning}
              className="app-checkbox"
            />
            {t("batch.fullOntology")}
          </label>
          <label className={FORM_OPTION_ROW_CLASS}>
            <input
              type="checkbox"
              checked={persistDebugOutput}
              onChange={(event) => onPersistDebugOutputChange(event.target.checked)}
              disabled={isRunning}
              className="app-checkbox"
            />
            {t("batch.persistDebug")}
          </label>

          <div className="grid grid-cols-2 gap-2 pt-1">
            <label className={FORM_FIELD_CLASS}>
              <span className={FORM_LABEL_CLASS}>{t("batch.parallelism")}</span>
              <input
                type="number"
                min={1}
                max={8}
                value={parallelWorkers}
                onChange={(event) => onParallelWorkersChange(Number.parseInt(event.target.value || "1", 10))}
                disabled={isRunning}
                className={FORM_COMPACT_CONTROL_CLASS}
              />
            </label>
            <label className={FORM_FIELD_CLASS}>
              <span className={FORM_LABEL_CLASS}>{t("batch.startDelayMs")}</span>
              <input
                type="number"
                min={0}
                value={startDelayMs}
                onChange={(event) => onStartDelayMsChange(Number.parseInt(event.target.value || "0", 10))}
                disabled={isRunning}
                className={FORM_COMPACT_CONTROL_CLASS}
              />
              <span className={FORM_HELP_TEXT_CLASS}>{t("batch.startDelayHint")}</span>
            </label>
          </div>
        </section>
      </div>

      <section className={FORM_CARD_SECTION_CLASS}>
        <h3 className={FORM_SECTION_TITLE_CLASS}>{t("batch.annotation")}</h3>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          <label className={FORM_FIELD_CLASS}>
            <span className={FORM_LABEL_CLASS}>{t("batch.model")}</span>
            <select
              value={annotationModel}
              onChange={(event) => onAnnotationModelChange(event.target.value)}
              disabled={isRunning || isLoadingOptions}
              className={FORM_CONTROL_CLASS}
            >
              <option value="">{t("batch.choose")}</option>
              {annotationModels.map((model) => (
                <option key={`annotation-${modelOptionKey(model)}`} value={modelOptionKey(model)}>
                  {model.display_name} ({model.provider})
                </option>
              ))}
            </select>
          </label>
          <label className={FORM_FIELD_CLASS}>
            <span className={FORM_LABEL_CLASS}>{t("batch.guidelineVersion")}</span>
            <select
              value={annotationGuidelineVersion}
              onChange={(event) => onAnnotationGuidelineVersionChange(event.target.value)}
              disabled={isRunning || isLoadingOptions}
              className={FORM_CONTROL_CLASS}
            >
              <option value="">{t("batch.choose")}</option>
              {availableAnnotationVersions.map((version) => (
                <option key={`annotation-version-${version}`} value={version}>
                  {version}
                </option>
              ))}
            </select>
          </label>
          <label className={FORM_FIELD_CLASS}>
            <span className={FORM_LABEL_CLASS}>{t("batch.minVersionOptional")}</span>
            <input
              type="text"
              value={annotationMinVersion}
              onChange={(event) => onAnnotationMinVersionChange(event.target.value)}
              disabled={isRunning}
              className={FORM_CONTROL_CLASS}
            />
          </label>
          <label className={FORM_FIELD_CLASS}>
            <span className={FORM_LABEL_CLASS}>{t("batch.topN")}</span>
            <input
              type="number"
              min={1}
              value={annotationTopN}
              onChange={(event) => onAnnotationTopNChange(Number.parseInt(event.target.value || "1", 10))}
              disabled={isRunning}
              className={FORM_CONTROL_CLASS}
            />
          </label>
          <label className={FORM_FIELD_CLASS}>
            <span className={FORM_LABEL_CLASS}>{t("batch.exampleLimit")}</span>
            <input
              type="number"
              min={1}
              value={annotationExampleLimit}
              onChange={(event) =>
                onAnnotationExampleLimitChange(Number.parseInt(event.target.value || "1", 10))
              }
              disabled={isRunning}
              className={FORM_CONTROL_CLASS}
            />
          </label>
        </div>
      </section>

      <section className={FORM_CARD_SECTION_CLASS}>
        <h3 className={FORM_SECTION_TITLE_CLASS}>{t("batch.ontology")}</h3>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          <label className={FORM_FIELD_CLASS}>
            <span className={FORM_LABEL_CLASS}>{t("batch.model")}</span>
            <select
              value={ontologyModel}
              onChange={(event) => onOntologyModelChange(event.target.value)}
              disabled={isRunning || isLoadingOptions}
              className={FORM_CONTROL_CLASS}
            >
              <option value="">{t("batch.choose")}</option>
              {ontologyModels.map((model) => (
                <option key={`ontology-${modelOptionKey(model)}`} value={modelOptionKey(model)}>
                  {model.display_name} ({model.provider})
                </option>
              ))}
            </select>
          </label>
          <label className={FORM_FIELD_CLASS}>
            <span className={FORM_LABEL_CLASS}>{t("batch.targetVersion")}</span>
            <select
              value={ontologyRecordVersion}
              onChange={(event) => onOntologyRecordVersionChange(event.target.value)}
              disabled={isRunning || isLoadingOptions}
              className={FORM_CONTROL_CLASS}
            >
              <option value="">{t("batch.choose")}</option>
              {availableOntologyVersions.map((version) => (
                <option key={`ontology-record-version-${version}`} value={version}>
                  {version}
                </option>
              ))}
            </select>
          </label>
          <label className={FORM_FIELD_CLASS}>
            <span className={FORM_LABEL_CLASS}>{t("batch.contextVersion")}</span>
            <select
              value={ontologyContextVersion}
              onChange={(event) => onOntologyContextVersionChange(event.target.value)}
              disabled={isRunning || isLoadingOptions}
              className={FORM_CONTROL_CLASS}
            >
              <option value="">{t("batch.choose")}</option>
              {availableOntologyVersions.map((version) => (
                <option key={`ontology-context-version-${version}`} value={version}>
                  {version}
                </option>
              ))}
            </select>
          </label>
          <label className={FORM_FIELD_CLASS}>
            <span className={FORM_LABEL_CLASS}>{t("batch.minExampleVersion")}</span>
            <select
              value={ontologyMinExampleVersion}
              onChange={(event) => onOntologyMinExampleVersionChange(event.target.value)}
              disabled={isRunning || isLoadingOptions}
              className={FORM_CONTROL_CLASS}
            >
              <option value="">{t("batch.choose")}</option>
              {availableOntologyVersions.map((version) => (
                <option key={`ontology-min-example-version-${version}`} value={version}>
                  {version}
                </option>
              ))}
            </select>
          </label>
        </div>
        <OntologyUserInputField
          id="batch-ontology-user-input"
          label={t("batch.userInput")}
          required
          value={ontologyUserInput}
          onChange={onOntologyUserInputChange}
          disabled={isRunning}
          placeholder={t("ontologyGen.userPromptPlaceholder")}
          hint={t("ontologyGen.userPromptHint")}
        />
      </section>

      <ModelProviderNotice providers={unavailableModelProviders} />
      {optionsError || runError ? (
        <StatusMessage tone="error" className="mt-6">
          {optionsError || runError}
        </StatusMessage>
      ) : null}

      {isRunning ? (
        <StatusMessage tone="info" className="mt-6">
          {t("batch.progress", { done: completedCount, total: plannedIdsCount })}
          {activeRegestIds.length > 0 ? (
            <>
              {" "}
              | {t("batch.active")}: <strong>{activeRegestIds.join(", ")}</strong>
            </>
          ) : null}
        </StatusMessage>
      ) : null}
    </>
  );
}
