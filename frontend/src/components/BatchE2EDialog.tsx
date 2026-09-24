import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { parseRegestIdsInput } from "../utils/regestIdParser";
import { DEFAULT_ONTOLOGY_USER_PROMPT } from "../config/defaultPrompts";
import { useTranslation } from "react-i18next";
import { localizeBatchBackendMessage } from "../i18n/backendMessages";
import { createApiClient } from "../api/client";
import { apiUrl } from "../config/api";
import { ExistingDataPolicy, useBatchE2EState } from "../hooks/useBatchE2EState";
import { normalizeTagVersion, useGithubTags } from "../hooks/useGithubTags";
import { useModelCatalog } from "../hooks/useModelCatalog";
import { useOntologyBranch } from "../ontologyBranch/OntologyBranchContext";
import ModalShell from "./ui/ModalShell";
import AppButton from "./ui/AppButton";
import BatchE2EForm from "./batch/BatchE2EForm";
import BatchRunResultsTable from "./batch/BatchRunResultsTable";
import DownloadMenu from "./ui/DownloadMenu";
import { DownloadFormat, downloadFile, formatBodyForDownload, formatDownloadFilename } from "../utils/download";
import {
  createBatchReportPayload,
  createSemanticBatchExportPayload,
  runBatchE2E,
  validateBatchRun,
} from "./batch/batchRun";
import ConfirmDialog from "./ConfirmDialog";

const FALLBACK_BATCH_WARNING_REGEST_THRESHOLD = 15;
const FALLBACK_ESTIMATED_MINUTES_PER_REGEST = 5;

interface BatchRuntimeConfigResponse {
  success?: boolean;
  batch_warning_regest_threshold?: number;
  batch_estimated_minutes_per_regest?: number;
}

interface RegestExportResponse {
  success: boolean;
  requested_count: number;
  found_count: number;
  missing_regest_ids: string[];
  items: Array<Record<string, unknown>>;
}

type PendingDelete = {
  regestId: string;
  version: string;
};

interface BatchE2EDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onDataUpdate?: () => Promise<void>;
}

function formatMinutes(minutes: number): string {
  if (!Number.isFinite(minutes) || minutes <= 0) {
    return "<1";
  }
  if (minutes >= 120) {
    return `${(minutes / 60).toFixed(1)} h`;
  }
  return `${Math.round(minutes)} min`;
}

function formatBatchExportContent(payload: Record<string, unknown>, format: DownloadFormat): string {
  if (format === "json") {
    return formatBodyForDownload(payload, format);
  }

  const readableSummary = Array.isArray(payload.readable_summary)
    ? payload.readable_summary.filter((item): item is string => typeof item === "string")
    : [];
  const overview = (payload.overview || {}) as Record<string, unknown>;
  const regestIndex = Array.isArray(payload.regest_index)
    ? payload.regest_index as Array<Record<string, unknown>>
    : [];

  const regestLines = regestIndex.map((item, index) => {
    const regestId = String(item.regest_id || "");
    const status = String(item.status || "unknown");
    const records = Number(item.exported_records || 0);
    const message = item.message ? ` - ${String(item.message)}` : "";
    return `${index + 1}. ${regestId} [${status}] records=${records}${message}`;
  });

  if (format === "md") {
    return [
      "# Batch E2E Export",
      "",
      "## Overview",
      `- Requested regests: ${String(overview.requested_regests ?? "")}`,
      `- Found regests: ${String(overview.found_regests ?? "")}`,
      `- Missing regests: ${String(overview.missing_regests ?? "")}`,
      `- Batch total: ${String(overview.batch_total ?? "")}`,
      `- Success: ${String(overview.batch_success ?? "")}`,
      `- Skipped: ${String(overview.batch_skipped ?? "")}`,
      `- Error: ${String(overview.batch_error ?? "")}`,
      "",
      "## Readable Summary",
      ...(readableSummary.length > 0 ? readableSummary.map((line) => `- ${line}`) : ["- No summary"]),
      "",
      "## Regest Index",
      ...(regestLines.length > 0 ? regestLines : ["- No regest index entries"]),
    ].join("\n");
  }

  return [
    "Batch E2E Export",
    "",
    "Overview",
    `Requested regests: ${String(overview.requested_regests ?? "")}`,
    `Found regests: ${String(overview.found_regests ?? "")}`,
    `Missing regests: ${String(overview.missing_regests ?? "")}`,
    `Batch total: ${String(overview.batch_total ?? "")}`,
    `Success: ${String(overview.batch_success ?? "")}`,
    `Skipped: ${String(overview.batch_skipped ?? "")}`,
    `Error: ${String(overview.batch_error ?? "")}`,
    "",
    "Readable Summary",
    ...(readableSummary.length > 0 ? readableSummary : ["No summary"]),
    "",
    "Regest Index",
    ...(regestLines.length > 0 ? regestLines : ["No regest index entries"]),
  ].join("\n");
}

const BatchE2EDialog: React.FC<BatchE2EDialogProps> = ({ isOpen, onClose, onDataUpdate }) => {
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const { t } = useTranslation();
  const api = createApiClient(fetchJSON);

  const {
    idsInput,
    setIdsInput,
    includeAnnotations,
    setIncludeAnnotations,
    useOnlyExistingTerms,
    setUseOnlyExistingTerms,
    allowTextInterpretation,
    setAllowTextInterpretation,
    persistDebugOutput,
    setPersistDebugOutput,
    recreateExistingData,
    setRecreateExistingData,
    parallelWorkers,
    setParallelWorkers,
    startDelayMs,
    setStartDelayMs,
    annotationGuidelineVersion,
    setAnnotationGuidelineVersion,
    annotationMinVersion,
    setAnnotationMinVersion,
    annotationTopN,
    setAnnotationTopN,
    annotationExampleLimit,
    setAnnotationExampleLimit,
    ontologyRecordVersion,
    setOntologyRecordVersion,
    ontologyContextVersion,
    setOntologyContextVersion,
    ontologyMinExampleVersion,
    setOntologyMinExampleVersion,
    ontologyContextMode,
    setOntologyContextMode,
    ontologyUserInput,
    setOntologyUserInput,
    isRunning,
    setIsRunning,
    plannedIdsCount,
    setPlannedIdsCount,
    activeRegestIds,
    setActiveRegestIds,
    runResults,
    setRunResults,
    runError,
    setRunError,
    batchWarningRegestThreshold,
    setBatchWarningRegestThreshold,
    estimatedMinutesPerRegest,
    setEstimatedMinutesPerRegest,
  } = useBatchE2EState({
    defaultPrompt: DEFAULT_ONTOLOGY_USER_PROMPT,
    fallbackWarningThreshold: FALLBACK_BATCH_WARNING_REGEST_THRESHOLD,
    fallbackEstimatedMinutesPerRegest: FALLBACK_ESTIMATED_MINUTES_PER_REGEST,
  });

  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<PendingDelete | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const {
    models: annotationModels,
    selectedModel: annotationModel,
    selectedEntry: annotationModelEntry,
    setSelectedModel: setAnnotationModel,
    loading: annotationModelsLoading,
    error: annotationModelsError,
    unavailableProviders: annotationUnavailableProviders,
    reload: reloadAnnotationModels,
  } = useModelCatalog({
    api,
    useCase: "ner",
    noModelsError: t("ner.errors.noModels"),
    loadFailedError: t("ner.errors.modelsLoadFailed"),
  });

  const {
    models: ontologyModels,
    selectedModel: ontologyModel,
    selectedEntry: ontologyModelEntry,
    setSelectedModel: setOntologyModel,
    loading: ontologyModelsLoading,
    error: ontologyModelsError,
    unavailableProviders: ontologyUnavailableProviders,
    reload: reloadOntologyModels,
  } = useModelCatalog({
    api,
    useCase: "ontology",
    noModelsError: t("ontologyGen.errors.noModels"),
    loadFailedError: t("ontologyGen.errors.modelsLoadFailed"),
  });

  const {
    tags: annotationTags,
    loading: annotationTagsLoading,
    error: annotationTagsError,
    reload: reloadAnnotationTags,
  } = useGithubTags({ api, kind: "annotation", branch: activeBranch });

  const {
    tags: ontologyTags,
    loading: ontologyTagsLoading,
    error: ontologyTagsError,
    reload: reloadOntologyTags,
  } = useGithubTags({ api, kind: "ontology", branch: activeBranch });

  const [runtimeConfigLoading, setRuntimeConfigLoading] = useState(false);
  const [runtimeConfigError, setRuntimeConfigError] = useState<string | null>(null);
  const [isExportingResults, setIsExportingResults] = useState(false);
  const exportBaseName = useMemo(() => "e2e_batch_results", []);

  const loadOptions = useCallback(async () => {
    try {
      setRuntimeConfigLoading(true);
      setRuntimeConfigError(null);

      await Promise.all([
        reloadAnnotationModels(),
        reloadOntologyModels(),
        reloadAnnotationTags(),
        reloadOntologyTags(),
      ]);

      const runtimeConfig = await api.get<BatchRuntimeConfigResponse>("/api/workflow/e2e/config");
      const warningThreshold = Number(runtimeConfig?.batch_warning_regest_threshold);
      const minutesPerRegest = Number(runtimeConfig?.batch_estimated_minutes_per_regest);

      setBatchWarningRegestThreshold(
        Number.isFinite(warningThreshold) && warningThreshold >= 1
          ? Math.floor(warningThreshold)
          : FALLBACK_BATCH_WARNING_REGEST_THRESHOLD
      );
      setEstimatedMinutesPerRegest(
        Number.isFinite(minutesPerRegest) && minutesPerRegest > 0
          ? minutesPerRegest
          : FALLBACK_ESTIMATED_MINUTES_PER_REGEST
      );
    } catch (error) {
      setRuntimeConfigError(
        error instanceof Error ? error.message : t("batch.validation.optionsLoadFailed")
      );
      setBatchWarningRegestThreshold(FALLBACK_BATCH_WARNING_REGEST_THRESHOLD);
      setEstimatedMinutesPerRegest(FALLBACK_ESTIMATED_MINUTES_PER_REGEST);
    } finally {
      setRuntimeConfigLoading(false);
    }
  }, [
    api,
    reloadAnnotationModels,
    reloadOntologyModels,
    reloadAnnotationTags,
    reloadOntologyTags,
    setBatchWarningRegestThreshold,
    setEstimatedMinutesPerRegest,
    t,
  ]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    void loadOptions();
  }, [isOpen, loadOptions]);

  useEffect(() => {
    const latestAnnotationVersion = normalizeTagVersion(annotationTags[0]?.name || "");
    const latestOntologyVersion = normalizeTagVersion(ontologyTags[0]?.name || "");
    const availableAnnotationVersions = annotationTags.map((tag) => normalizeTagVersion(tag.name));
    const availableOntologyVersions = ontologyTags.map((tag) => normalizeTagVersion(tag.name));

    if (latestAnnotationVersion) {
      setAnnotationGuidelineVersion((previous) =>
        previous && availableAnnotationVersions.includes(previous) ? previous : latestAnnotationVersion
      );
      setAnnotationMinVersion((previous) =>
        previous && availableAnnotationVersions.includes(previous) ? previous : latestAnnotationVersion
      );
    }
    if (latestOntologyVersion) {
      setOntologyRecordVersion((previous) =>
        previous && availableOntologyVersions.includes(previous) ? previous : latestOntologyVersion
      );
      setOntologyContextVersion((previous) =>
        previous && availableOntologyVersions.includes(previous) ? previous : latestOntologyVersion
      );
      setOntologyMinExampleVersion((previous) =>
        previous && availableOntologyVersions.includes(previous) ? previous : latestOntologyVersion
      );
    }
  }, [
    annotationTags,
    ontologyTags,
    setAnnotationGuidelineVersion,
    setAnnotationMinVersion,
    setOntologyRecordVersion,
    setOntologyContextVersion,
    setOntologyMinExampleVersion,
  ]);

  const summary = useMemo(() => {
    const success = runResults.filter((item) => item.status === "success").length;
    const skipped = runResults.filter((item) => item.status === "skipped").length;
    const error = runResults.filter((item) => item.status === "error").length;
    return { success, skipped, error };
  }, [runResults]);

  const availableAnnotationVersions = annotationTags.map((tag) => normalizeTagVersion(tag.name));
  const availableOntologyVersions = ontologyTags.map((tag) => normalizeTagVersion(tag.name));
  const existingDataPolicy: ExistingDataPolicy = recreateExistingData ? "recreate" : "reuse";

  const parsedIdsPreview = useMemo(() => {
    try {
      return parseRegestIdsInput(idsInput);
    } catch {
      return [];
    }
  }, [idsInput]);

  const previewIdsCount = parsedIdsPreview.length;
  const showLargeBatchWarning = previewIdsCount > batchWarningRegestThreshold;

  const estimatedRuntime = useMemo(() => {
    if (previewIdsCount <= 0) {
      return null;
    }
    const workers = Math.max(1, Math.min(8, parallelWorkers));
    const serialMinutes = previewIdsCount * estimatedMinutesPerRegest;
    const waves = Math.ceil(previewIdsCount / workers);
    const staggerMinutes = (Math.max(0, previewIdsCount - 1) * Math.max(0, startDelayMs)) / 60000;
    return {
      serialMinutes,
      parallelMinutes: waves * estimatedMinutesPerRegest + staggerMinutes,
      workers,
    };
  }, [estimatedMinutesPerRegest, parallelWorkers, previewIdsCount, startDelayMs]);

  const runtimeEstimateDisplay = estimatedRuntime
    ? {
        parallel: formatMinutes(estimatedRuntime.parallelMinutes),
        serial: formatMinutes(estimatedRuntime.serialMinutes),
        workers: estimatedRuntime.workers,
      }
    : null;

  const isLoadingOptions =
    runtimeConfigLoading ||
    annotationModelsLoading ||
    ontologyModelsLoading ||
    annotationTagsLoading ||
    ontologyTagsLoading;

  const optionsError =
    runtimeConfigError ||
    annotationModelsError ||
    ontologyModelsError ||
    annotationTagsError ||
    ontologyTagsError;

  const openDeleteDialog = (regestId: string, version: string) => {
    setPendingDelete({ regestId, version });
    setDeleteError(null);
    setDeleteDialogOpen(true);
  };

  const closeDeleteDialog = () => {
    if (deleteLoading) {
      return;
    }
    setDeleteDialogOpen(false);
    setPendingDelete(null);
    setDeleteError(null);
  };

  const handleConfirmDelete = async () => {
    if (!pendingDelete) {
      closeDeleteDialog();
      return;
    }

    setDeleteLoading(true);
    setDeleteError(null);

    try {
      const response = await fetchJSON<{ success?: boolean; message?: string }>(apiUrl("/api/ontology/delete"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          regest_id: pendingDelete.regestId,
          version: pendingDelete.version,
          branch: activeBranch,
          delete_linked_annotations: true,
        }),
      });

      if (response && response.success === false) {
        setDeleteError(response.message || t("common.errorUnknown"));
        return;
      }

      // Remove from results list
      setRunResults((prev) => prev.filter((r) => !(r.regestId === pendingDelete.regestId && r.version === pendingDelete.version)));

      closeDeleteDialog();
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : t("common.errorUnknown"));
    } finally {
      setDeleteLoading(false);
    }
  };

  const handleStartBatch = async () => {
    let parsedIds: string[];
    try {
      parsedIds = parseRegestIdsInput(idsInput);
    } catch (error) {
      setRunError(error instanceof Error ? error.message : t("batch.validation.idsInvalid"));
      return;
    }

    const validationError = validateBatchRun({
      ids: parsedIds,
      annotationModel: annotationModelEntry?.provider_model_id ?? "",
      annotationProvider: annotationModelEntry?.provider ?? "",
      ontologyModel: ontologyModelEntry?.provider_model_id ?? "",
      ontologyProvider: ontologyModelEntry?.provider ?? "",
      annotationGuidelineVersion,
      ontologyRecordVersion,
      ontologyContextVersion,
      ontologyMinExampleVersion,
      ontologyUserInput,
      annotationTopN,
      annotationExampleLimit,
      parallelWorkers,
      startDelayMs,
      t,
    });
    if (validationError) {
      setRunError(validationError);
      return;
    }

    setRunError(null);
    setRunResults([]);
    setActiveRegestIds([]);
    setPlannedIdsCount(parsedIds.length);
    setIsRunning(true);

    try {
      await runBatchE2E({
        api,
        t,
        localizeBackendMessage: (message) => localizeBatchBackendMessage(t, message),
        parsedIds,
        workers: Math.max(1, Math.min(8, parallelWorkers)),
        startDelayMs,
        annotationModel: annotationModelEntry?.provider_model_id ?? "",
        annotationProvider: annotationModelEntry?.provider ?? "",
        annotationGuidelineVersion,
        annotationMinVersion,
        annotationTopN,
        annotationExampleLimit,
        ontologyRecordVersion,
        ontologyContextVersion,
        ontologyUserInput,
        ontologyMinExampleVersion,
        ontologyModel: ontologyModelEntry?.provider_model_id ?? "",
        ontologyProvider: ontologyModelEntry?.provider ?? "",
        ontologyContextMode,
        allowTextInterpretation,
        useOnlyExistingTerms,
        includeAnnotations,
        persistDebugOutput,
        existingDataPolicy,
        branch: activeBranch,
        setActiveRegestIds,
        setRunResults,
      });
    } finally {
      setIsRunning(false);
    }

    try {
      await onDataUpdate?.();
    } catch {
      // Ignore optional refresh failures after completion.
    }
  };

  const handleExportResults = async (format: DownloadFormat = "json") => {
    if (runResults.length === 0) {
      return;
    }
    setIsExportingResults(true);

    const reportPayload = createBatchReportPayload(summary, runResults, {
      includeAnnotations,
      useOnlyExistingTerms,
      allowTextInterpretation,
      persistDebugOutput,
      existingDataPolicy,
      parallelWorkers,
      startDelayMs,
      annotationModel: annotationModelEntry?.provider_model_id ?? "",
      annotationProvider: annotationModelEntry?.provider ?? "",
      annotationGuidelineVersion,
      annotationMinVersion,
      annotationTopN,
      annotationExampleLimit,
      ontologyModel: ontologyModelEntry?.provider_model_id ?? "",
      ontologyProvider: ontologyModelEntry?.provider ?? "",
      ontologyRecordVersion,
      ontologyContextVersion,
      ontologyMinExampleVersion,
      ontologyContextMode,
      branch: activeBranch,
    });

    try {
      const uniqueRegestIds = Array.from(
        new Set(
          runResults
            .map((item) => item.regestId?.trim())
            .filter((id): id is string => Boolean(id))
        )
      );

      const regestExport = await fetchJSON<RegestExportResponse>(apiUrl("/api/regests/export"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ regest_ids: uniqueRegestIds, branch: activeBranch }),
      });

      const exportPayload = createSemanticBatchExportPayload(reportPayload, regestExport);

      downloadFile({
        filename: formatDownloadFilename(exportBaseName, format),
        content: formatBatchExportContent(exportPayload as Record<string, unknown>, format),
        format,
      });
    } catch (error) {
      setRunError(error instanceof Error ? error.message : t("exportDialog.errors.startFailed"));
    } finally {
      setIsExportingResults(false);
    }
  };

  if (!isOpen) {
    return null;
  }

  return (
    <ModalShell
      title={t("batch.title")}
      subtitle={t("batch.subtitle")}
      onClose={onClose}
      closeDisabled={isRunning}
      size="5xl"
      zIndexClassName="z-[70]"
      bodyClassName="max-h-[calc(92vh-138px)] overflow-y-auto px-6 py-5"
      footer={
        <div className="flex items-center justify-end gap-3">
          <AppButton type="button" onClick={onClose} disabled={isRunning} variant="secondary">
            {t("common.close")}
          </AppButton>
          <AppButton
            type="button"
            onClick={handleStartBatch}
            disabled={isRunning || isLoadingOptions}
            variant="primary"
            className="font-semibold disabled:opacity-50"
          >
            {isRunning ? t("batch.running") : t("batch.start")}
          </AppButton>
        </div>
      }
    >
      <BatchE2EForm
        t={t}
        resultsExportAction={
          <DownloadMenu
            label={t("common.download", { defaultValue: "Download" })}
            disabled={isRunning || runResults.length === 0}
            busy={isExportingResults}
            defaultFilename={exportBaseName}
            onSelectFormat={handleExportResults}
          />
        }
        idsInput={idsInput}
        onIdsInputChange={setIdsInput}
        previewIdsCount={previewIdsCount}
        showLargeBatchWarning={showLargeBatchWarning}
        batchWarningRegestThreshold={batchWarningRegestThreshold}
        runtimeEstimate={runtimeEstimateDisplay}
        includeAnnotations={includeAnnotations}
        onIncludeAnnotationsChange={setIncludeAnnotations}
        recreateExistingData={recreateExistingData}
        onRecreateExistingDataChange={setRecreateExistingData}
        useOnlyExistingTerms={useOnlyExistingTerms}
        onUseOnlyExistingTermsChange={setUseOnlyExistingTerms}
        allowTextInterpretation={allowTextInterpretation}
        onAllowTextInterpretationChange={setAllowTextInterpretation}
        ontologyContextMode={ontologyContextMode}
        onOntologyContextModeChange={setOntologyContextMode}
        persistDebugOutput={persistDebugOutput}
        onPersistDebugOutputChange={setPersistDebugOutput}
        parallelWorkers={parallelWorkers}
        onParallelWorkersChange={setParallelWorkers}
        startDelayMs={startDelayMs}
        onStartDelayMsChange={setStartDelayMs}
        annotationModel={annotationModel}
        annotationModels={annotationModels}
        onAnnotationModelChange={setAnnotationModel}
        annotationGuidelineVersion={annotationGuidelineVersion}
        onAnnotationGuidelineVersionChange={setAnnotationGuidelineVersion}
        annotationMinVersion={annotationMinVersion}
        onAnnotationMinVersionChange={setAnnotationMinVersion}
        annotationTopN={annotationTopN}
        onAnnotationTopNChange={setAnnotationTopN}
        annotationExampleLimit={annotationExampleLimit}
        onAnnotationExampleLimitChange={setAnnotationExampleLimit}
        ontologyModel={ontologyModel}
        ontologyModels={ontologyModels}
        onOntologyModelChange={setOntologyModel}
        ontologyRecordVersion={ontologyRecordVersion}
        onOntologyRecordVersionChange={setOntologyRecordVersion}
        ontologyContextVersion={ontologyContextVersion}
        onOntologyContextVersionChange={setOntologyContextVersion}
        ontologyMinExampleVersion={ontologyMinExampleVersion}
        onOntologyMinExampleVersionChange={setOntologyMinExampleVersion}
        ontologyUserInput={ontologyUserInput}
        onOntologyUserInputChange={setOntologyUserInput}
        availableAnnotationVersions={availableAnnotationVersions}
        availableOntologyVersions={availableOntologyVersions}
        optionsError={optionsError}
        unavailableModelProviders={Array.from(new Set([...annotationUnavailableProviders, ...ontologyUnavailableProviders]))}
        runError={runError}
        isRunning={isRunning}
        isLoadingOptions={isLoadingOptions}
        plannedIdsCount={plannedIdsCount}
        completedCount={runResults.filter((item) => item.status !== "running").length}
        activeRegestIds={activeRegestIds}
      />

      <BatchRunResultsTable
        results={runResults}
        onExport={() => {
          void handleExportResults("json");
        }}
        isExporting={isExportingResults}
        summary={summary}
        t={t}
        onDelete={openDeleteDialog}
      />
       <ConfirmDialog
        isOpen={deleteDialogOpen}
        title={t("batch.deleteTitle")}
        message={
          pendingDelete
            ? `${t("batch.deleteMessage", { id: pendingDelete.regestId, version: pendingDelete.version })}${
                deleteError ? `\n\n${deleteError}` : ""
              }`
            : ""
        }
        confirmText={t("drawer.delete")}
        cancelText={t("common.cancel")}
        isDangerous={true}
        onConfirm={() => {
          void handleConfirmDelete();
        }}
        onCancel={closeDeleteDialog}
        isLoading={deleteLoading}
      />
    </ModalShell>
  );
};

export default BatchE2EDialog;
