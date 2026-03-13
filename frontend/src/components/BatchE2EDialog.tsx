import React, { useCallback, useEffect, useMemo, useState } from "react";
import { XMarkIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import { ApiError } from "../utils/apiError";
import { ModelCatalogEntry, ModelCatalogResponse } from "../types/modelCatalog";
import { parseRegestIdsInput } from "../utils/regestIdParser";
import { DEFAULT_ONTOLOGY_USER_PROMPT } from "../config/defaultPrompts";
import { useTranslation } from "react-i18next";
import { localizeBatchBackendMessage } from "../i18n/backendMessages";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname) ? "http://localhost:8000" : "";
type ContextMode = "rag" | "full_ontology";
type RunStatus = "success" | "error" | "skipped";
type ExistingDataPolicy = "reuse" | "recreate";
const FALLBACK_BATCH_WARNING_REGEST_THRESHOLD = 15;
const FALLBACK_ESTIMATED_MINUTES_PER_REGEST = 5;

interface GitHubTag {
  name: string;
  commit: string;
}

interface RunResultItem {
  order: number;
  regestId: string;
  status: RunStatus;
  message: string;
  startedAt: string;
  finishedAt: string;
  durationSeconds: number;
}

interface BatchRuntimeConfigResponse {
  success?: boolean;
  batch_warning_regest_threshold?: number;
  batch_estimated_minutes_per_regest?: number;
}

interface BatchE2EDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onDataUpdate?: () => Promise<void>;
}

function normalizeTagVersion(tagName: string): string {
  return tagName.startsWith("v") ? tagName.slice(1) : tagName;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

const BatchE2EDialog: React.FC<BatchE2EDialogProps> = ({
  isOpen,
  onClose,
  onDataUpdate,
}) => {
  const { fetchJSON } = useAuth();
  const { t } = useTranslation();

  const [idsInput, setIdsInput] = useState("");
  const [includeAnnotations, setIncludeAnnotations] = useState(true);
  const [useOnlyExistingTerms, setUseOnlyExistingTerms] = useState(false);
  const [persistDebugOutput, setPersistDebugOutput] = useState(false);
  const [recreateExistingData, setRecreateExistingData] = useState(false);
  const [parallelWorkers, setParallelWorkers] = useState(1);
  const [startDelayMs, setStartDelayMs] = useState(0);

  const [annotationModels, setAnnotationModels] = useState<ModelCatalogEntry[]>([]);
  const [ontologyModels, setOntologyModels] = useState<ModelCatalogEntry[]>([]);
  const [annotationModel, setAnnotationModel] = useState("");
  const [ontologyModel, setOntologyModel] = useState("");

  const [annotationTags, setAnnotationTags] = useState<GitHubTag[]>([]);
  const [ontologyTags, setOntologyTags] = useState<GitHubTag[]>([]);
  const [annotationGuidelineVersion, setAnnotationGuidelineVersion] = useState("");
  const [annotationMinVersion, setAnnotationMinVersion] = useState("");
  const [annotationTopN, setAnnotationTopN] = useState(5);
  const [annotationExampleLimit, setAnnotationExampleLimit] = useState(10);

  const [ontologyRecordVersion, setOntologyRecordVersion] = useState("");
  const [ontologyContextVersion, setOntologyContextVersion] = useState("");
  const [ontologyMinExampleVersion, setOntologyMinExampleVersion] = useState("");
  const [ontologyContextMode, setOntologyContextMode] = useState<ContextMode>("rag");
  const [ontologyUserInput, setOntologyUserInput] = useState(DEFAULT_ONTOLOGY_USER_PROMPT);

  const [isLoadingOptions, setIsLoadingOptions] = useState(false);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [plannedIdsCount, setPlannedIdsCount] = useState(0);
  const [activeRegestIds, setActiveRegestIds] = useState<string[]>([]);
  const [runResults, setRunResults] = useState<RunResultItem[]>([]);
  const [runError, setRunError] = useState<string | null>(null);
  const [batchWarningRegestThreshold, setBatchWarningRegestThreshold] = useState(
    FALLBACK_BATCH_WARNING_REGEST_THRESHOLD
  );
  const [estimatedMinutesPerRegest, setEstimatedMinutesPerRegest] = useState(
    FALLBACK_ESTIMATED_MINUTES_PER_REGEST
  );

  const loadOptions = useCallback(async () => {
    try {
      setIsLoadingOptions(true);
      setOptionsError(null);

      const [
        annotationModelsResponse,
        ontologyModelsResponse,
        annotationTagsResponse,
        ontologyTagsResponse,
        runtimeConfigResponse,
      ] = await Promise.all([
        fetchJSON<ModelCatalogResponse>(`${API_BASE}/api/models/catalog?use_case=ner`),
        fetchJSON<ModelCatalogResponse>(`${API_BASE}/api/models/catalog?use_case=ontology`),
        fetchJSON<{ success: boolean; tags: GitHubTag[] }>(`${API_BASE}/api/github_annotation/tags`),
        fetchJSON<{ success: boolean; tags: GitHubTag[] }>(`${API_BASE}/api/github_ontology/tags`),
        fetchJSON<BatchRuntimeConfigResponse>(`${API_BASE}/api/workflow/e2e/config`),
      ]);

      const nextAnnotationModels = Array.isArray(annotationModelsResponse.models)
        ? annotationModelsResponse.models
        : [];
      const nextOntologyModels = Array.isArray(ontologyModelsResponse.models)
        ? ontologyModelsResponse.models
        : [];

      setAnnotationModels(nextAnnotationModels);
      setOntologyModels(nextOntologyModels);

      const annotationDefault = String(annotationModelsResponse.default_model || "").trim();
      const ontologyDefault = String(ontologyModelsResponse.default_model || "").trim();

      setAnnotationModel((prev) => {
        if (nextAnnotationModels.some((item) => item.input_name === prev)) {
          return prev;
        }
        if (nextAnnotationModels.some((item) => item.input_name === annotationDefault)) {
          return annotationDefault;
        }
        return nextAnnotationModels[0]?.input_name || "";
      });

      setOntologyModel((prev) => {
        if (nextOntologyModels.some((item) => item.input_name === prev)) {
          return prev;
        }
        if (nextOntologyModels.some((item) => item.input_name === ontologyDefault)) {
          return ontologyDefault;
        }
        return nextOntologyModels[0]?.input_name || "";
      });

      const nextAnnotationTags =
        annotationTagsResponse?.success && Array.isArray(annotationTagsResponse.tags)
          ? annotationTagsResponse.tags
          : [];
      const nextOntologyTags =
        ontologyTagsResponse?.success && Array.isArray(ontologyTagsResponse.tags)
          ? ontologyTagsResponse.tags
          : [];

      setAnnotationTags(nextAnnotationTags);
      setOntologyTags(nextOntologyTags);

      const latestAnnotationVersion = normalizeTagVersion(nextAnnotationTags[0]?.name || "");
      const latestOntologyVersion = normalizeTagVersion(nextOntologyTags[0]?.name || "");

      setAnnotationGuidelineVersion((prev) => prev || latestAnnotationVersion);
      setAnnotationMinVersion((prev) => prev || latestAnnotationVersion);
      setOntologyRecordVersion((prev) => prev || latestOntologyVersion);
      setOntologyContextVersion((prev) => prev || latestOntologyVersion);
      setOntologyMinExampleVersion((prev) => prev || latestOntologyVersion);

      const warningThreshold = Number(runtimeConfigResponse?.batch_warning_regest_threshold);
      if (Number.isFinite(warningThreshold) && warningThreshold >= 1) {
        setBatchWarningRegestThreshold(Math.floor(warningThreshold));
      } else {
        setBatchWarningRegestThreshold(FALLBACK_BATCH_WARNING_REGEST_THRESHOLD);
      }

      const minutesPerRegest = Number(runtimeConfigResponse?.batch_estimated_minutes_per_regest);
      if (Number.isFinite(minutesPerRegest) && minutesPerRegest > 0) {
        setEstimatedMinutesPerRegest(minutesPerRegest);
      } else {
        setEstimatedMinutesPerRegest(FALLBACK_ESTIMATED_MINUTES_PER_REGEST);
      }
    } catch (error) {
      setOptionsError(
        error instanceof Error ? error.message : t("batch.validation.optionsLoadFailed")
      );
      setBatchWarningRegestThreshold(FALLBACK_BATCH_WARNING_REGEST_THRESHOLD);
      setEstimatedMinutesPerRegest(FALLBACK_ESTIMATED_MINUTES_PER_REGEST);
    } finally {
      setIsLoadingOptions(false);
    }
  }, [fetchJSON, t]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    void loadOptions();
  }, [isOpen, loadOptions]);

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
    const parallelMinutes = waves * estimatedMinutesPerRegest + staggerMinutes;
    return {
      serialMinutes,
      parallelMinutes,
      workers,
    };
  }, [estimatedMinutesPerRegest, parallelWorkers, previewIdsCount, startDelayMs]);

  const formatMinutes = (minutes: number): string => {
    if (!Number.isFinite(minutes) || minutes <= 0) {
      return "<1";
    }
    if (minutes >= 120) {
      return `${(minutes / 60).toFixed(1)} h`;
    }
    return `${Math.round(minutes)} min`;
  };

  const validateBeforeRun = (ids: string[]): string | null => {
    if (ids.length === 0) {
      return t("batch.validation.idsRequired");
    }
    if (!annotationModel) {
      return t("batch.validation.annotationModelRequired");
    }
    if (!ontologyModel) {
      return t("batch.validation.ontologyModelRequired");
    }
    if (!annotationGuidelineVersion.trim()) {
      return t("batch.validation.annotationGuidelineRequired");
    }
    if (!ontologyRecordVersion.trim()) {
      return t("batch.validation.targetVersionRequired");
    }
    if (!ontologyContextVersion.trim()) {
      return t("batch.validation.contextVersionRequired");
    }
    if (!ontologyMinExampleVersion.trim()) {
      return t("batch.validation.minExampleVersionRequired");
    }
    if (!ontologyUserInput.trim()) {
      return t("batch.validation.userInputRequired");
    }
    if (annotationTopN < 1) {
      return t("batch.validation.topNMin");
    }
    if (annotationExampleLimit < 1) {
      return t("batch.validation.exampleLimitMin");
    }
    if (parallelWorkers < 1) {
      return t("batch.validation.parallelismMin");
    }
    if (parallelWorkers > 8) {
      return t("batch.validation.parallelismMax");
    }
    if (startDelayMs < 0) {
      return t("batch.validation.startDelayMin");
    }
    return null;
  };

  const handleStartBatch = async () => {
    let parsedIds: string[];
    try {
      parsedIds = parseRegestIdsInput(idsInput);
    } catch (error) {
      setRunError(error instanceof Error ? error.message : t("batch.validation.idsInvalid"));
      return;
    }

    const validationError = validateBeforeRun(parsedIds);
    if (validationError) {
      setRunError(validationError);
      return;
    }

    setRunError(null);
    setRunResults([]);
    setActiveRegestIds([]);
    setPlannedIdsCount(parsedIds.length);
    setIsRunning(true);

    const workers = Math.max(1, Math.min(8, parallelWorkers));
    const delayBetweenStartsMs = Math.max(0, startDelayMs);
    const orderedResults: Array<RunResultItem | undefined> = new Array(parsedIds.length);

    let nextIndex = 0;
    let nextAllowedStartAt = Date.now();

    const reserveNextStartSlot = async () => {
      const now = Date.now();
      const waitMs = Math.max(0, nextAllowedStartAt - now);
      nextAllowedStartAt = Math.max(nextAllowedStartAt, now) + delayBetweenStartsMs;
      if (waitMs > 0) {
        await sleep(waitMs);
      }
    };

    const upsertResult = (result: RunResultItem) => {
      orderedResults[result.order] = result;
      const sortedResults = orderedResults
        .filter((entry): entry is RunResultItem => Boolean(entry))
        .sort((left, right) => left.order - right.order);
      setRunResults(sortedResults);
    };

    const runSingle = async (order: number, regestId: string) => {
      await reserveNextStartSlot();
      setActiveRegestIds((prev) => [...prev, regestId]);

      const startedAt = new Date();
      const startedPerf = performance.now();

      const payload = {
        regest_id: regestId,
        annotation: {
          model: annotationModel,
          guideline_version: annotationGuidelineVersion,
          min_version: annotationMinVersion.trim() || undefined,
          top_n: annotationTopN,
          example_limit: annotationExampleLimit,
        },
        ontology: {
          version: ontologyRecordVersion,
          ontology_version: ontologyContextVersion,
          user_input: ontologyUserInput,
          min_example_version: ontologyMinExampleVersion,
          model_name: ontologyModel,
          context_mode: ontologyContextMode,
          use_only_existing_ontology_terms: useOnlyExistingTerms,
          include_annotations: includeAnnotations,
        },
        persist_debug_output: persistDebugOutput,
        existing_data_policy: existingDataPolicy,
      };

      try {
        const response = await fetchJSON<{
          success?: boolean;
          message?: string;
          message_key?: string;
          reused_existing_data?: boolean;
        }>(`${API_BASE}/api/workflow/e2e/run`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });

        const isSuccess = Boolean(response?.success);
        const reusedExistingData = Boolean(response?.reused_existing_data);
        const status: RunStatus = isSuccess
          ? reusedExistingData
            ? "skipped"
            : "success"
          : "error";

        upsertResult({
          order,
          regestId,
          status,
          message:
            localizeBatchBackendMessage(t, response?.message) ||
            (isSuccess ? t("batch.statusValue.success") : t("common.errorUnknown")),
          startedAt: startedAt.toISOString(),
          finishedAt: new Date().toISOString(),
          durationSeconds: Number(((performance.now() - startedPerf) / 1000).toFixed(3)),
        });
      } catch (error) {
        if (error instanceof ApiError && error.status === 409) {
          upsertResult({
            order,
            regestId,
            status: "skipped",
            message: localizeBatchBackendMessage(t, error.message),
            startedAt: startedAt.toISOString(),
            finishedAt: new Date().toISOString(),
            durationSeconds: Number(((performance.now() - startedPerf) / 1000).toFixed(3)),
          });
        } else {
          upsertResult({
            order,
            regestId,
            status: "error",
            message: error instanceof Error ? error.message : t("common.errorUnknown"),
            startedAt: startedAt.toISOString(),
            finishedAt: new Date().toISOString(),
            durationSeconds: Number(((performance.now() - startedPerf) / 1000).toFixed(3)),
          });
        }
      } finally {
        setActiveRegestIds((prev) => prev.filter((id) => id !== regestId));
      }
    };

    const runWorker = async () => {
      while (true) {
        const currentIndex = nextIndex;
        if (currentIndex >= parsedIds.length) {
          break;
        }
        nextIndex += 1;
        await runSingle(currentIndex, parsedIds[currentIndex]);
      }
    };

    await Promise.all(Array.from({ length: workers }, () => runWorker()));

    setIsRunning(false);

    try {
      await onDataUpdate?.();
    } catch {
      // Ignore optional refresh errors after batch completion.
    }
  };

  const handleExportResults = () => {
    if (runResults.length === 0) {
      return;
    }

    const reportPayload = {
      created_at: new Date().toISOString(),
      total: runResults.length,
      success: summary.success,
      skipped: summary.skipped,
      error: summary.error,
      configuration: {
        include_annotations: includeAnnotations,
        use_only_existing_ontology_terms: useOnlyExistingTerms,
        persist_debug_output: persistDebugOutput,
        existing_data_policy: existingDataPolicy,
        parallel_workers: parallelWorkers,
        start_delay_ms: startDelayMs,
        annotation_model: annotationModel,
        annotation_guideline_version: annotationGuidelineVersion,
        annotation_min_version: annotationMinVersion || null,
        annotation_top_n: annotationTopN,
        annotation_example_limit: annotationExampleLimit,
        ontology_model: ontologyModel,
        ontology_record_version: ontologyRecordVersion,
        ontology_context_version: ontologyContextVersion,
        ontology_min_example_version: ontologyMinExampleVersion,
        ontology_context_mode: ontologyContextMode,
      },
      results: runResults,
    };

    const blob = new Blob([JSON.stringify(reportPayload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `e2e_batch_results_${new Date().toISOString().replace(/[:.]/g, "-")}.json`;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    URL.revokeObjectURL(url);
  };

  if (!isOpen) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-black/50 p-4">
      <div className="relative max-h-[92vh] w-full max-w-5xl overflow-hidden rounded-xl bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
          <div>
            <h2 className="text-xl font-semibold text-gray-900">{t("batch.title")}</h2>
            <p className="text-sm text-gray-600">
              {t("batch.subtitle")}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isRunning}
            className="rounded-md p-2 text-gray-500 hover:bg-gray-100 hover:text-gray-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <XMarkIcon className="h-5 w-5" />
          </button>
        </div>
        <div className="max-h-[calc(92vh-138px)] overflow-y-auto px-6 py-5">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="space-y-3 rounded-lg border border-gray-200 p-4">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-gray-700">
                {t("batch.regestIds")}
              </h3>
              <textarea
                value={idsInput}
                onChange={(event) => setIdsInput(event.target.value)}
                placeholder={"10300077-10300078\n10600088"}
                className="h-44 w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                disabled={isRunning}
              />
              <p className="text-xs text-gray-500">
                {t("batch.idsHint")}
              </p>
              {showLargeBatchWarning && estimatedRuntime && (
                <div className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900">
                  <p className="font-semibold">
                    {t("batch.warningTitle", {
                      count: previewIdsCount,
                      threshold: batchWarningRegestThreshold,
                    })}
                  </p>
                  <p className="mt-1">
                    {t("batch.warningRuntime", {
                      parallel: formatMinutes(estimatedRuntime.parallelMinutes),
                      workers: estimatedRuntime.workers,
                      serial: formatMinutes(estimatedRuntime.serialMinutes),
                    })}
                  </p>
                  <p className="mt-1">
                    {t("batch.warningCosts")}
                  </p>
                </div>
              )}
            </section>

            <section className="space-y-3 rounded-lg border border-gray-200 p-4">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-gray-700">
                {t("batch.options")}
              </h3>

              <label className="flex items-start gap-2 text-sm text-gray-800">
                <input
                  type="checkbox"
                  checked={includeAnnotations}
                  onChange={(event) => setIncludeAnnotations(event.target.checked)}
                  disabled={isRunning}
                  className="mt-1"
                />
                <span>
                  <span className="font-medium">{t("batch.includeAnnotations")}</span>
                  <span className="mt-0.5 block text-xs text-gray-600">
                    {t("batch.includeAnnotationsHint")}
                  </span>
                </span>
              </label>

              <label className="flex items-start gap-2 text-sm text-gray-800">
                <input
                  type="checkbox"
                  checked={recreateExistingData}
                  onChange={(event) => setRecreateExistingData(event.target.checked)}
                  disabled={isRunning}
                  className="mt-1"
                />
                <span>
                  <span className="font-medium">{t("batch.recreate")}</span>
                  <span className="mt-0.5 block text-xs text-gray-600">
                    {t("batch.recreateHint")}
                  </span>
                </span>
              </label>

              <label className="flex items-center gap-2 text-sm text-gray-800">
                <input
                  type="checkbox"
                  checked={useOnlyExistingTerms}
                  onChange={(event) => setUseOnlyExistingTerms(event.target.checked)}
                  disabled={isRunning}
                />
                {t("batch.onlyExistingTerms")}
              </label>
              <label className="flex items-center gap-2 text-sm text-gray-800">
                <input
                  type="checkbox"
                  checked={ontologyContextMode === "full_ontology"}
                  onChange={(event) =>
                    setOntologyContextMode(event.target.checked ? "full_ontology" : "rag")
                  }
                  disabled={isRunning}
                />
                {t("batch.fullOntology")}
              </label>
              <label className="flex items-center gap-2 text-sm text-gray-800">
                <input
                  type="checkbox"
                  checked={persistDebugOutput}
                  onChange={(event) => setPersistDebugOutput(event.target.checked)}
                  disabled={isRunning}
                />
                {t("batch.persistDebug")}
              </label>

              <div className="grid grid-cols-2 gap-2 pt-1">
                <label className="text-sm">
                  <span className="mb-1 block text-gray-700">{t("batch.parallelism")}</span>
                  <input
                    type="number"
                    min={1}
                    max={8}
                    value={parallelWorkers}
                    onChange={(event) =>
                      setParallelWorkers(Number.parseInt(event.target.value || "1", 10))
                    }
                    disabled={isRunning}
                    className="w-full rounded-md border border-gray-300 px-2 py-1.5"
                  />
                </label>
                <label className="text-sm">
                  <span className="mb-1 block text-gray-700">{t("batch.startDelayMs")}</span>
                  <input
                    type="number"
                    min={0}
                    value={startDelayMs}
                    onChange={(event) =>
                      setStartDelayMs(Number.parseInt(event.target.value || "0", 10))
                    }
                    disabled={isRunning}
                    className="w-full rounded-md border border-gray-300 px-2 py-1.5"
                  />
                </label>
              </div>
            </section>
          </div>

          <section className="mt-6 space-y-4 rounded-lg border border-gray-200 p-4">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-gray-700">
              {t("batch.annotation")}
              </h3>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
              <label className="text-sm">
                <span className="mb-1 block text-gray-700">{t("batch.model")}</span>
                <select
                  value={annotationModel}
                  onChange={(event) => setAnnotationModel(event.target.value)}
                  disabled={isRunning || isLoadingOptions}
                  className="w-full rounded-md border border-gray-300 px-3 py-2"
                >
                  <option value="">{t("batch.choose")}</option>
                  {annotationModels.map((model) => (
                    <option key={`annotation-${model.input_name}`} value={model.input_name}>
                      {model.display_name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                <span className="mb-1 block text-gray-700">{t("batch.guidelineVersion")}</span>
                <select
                  value={annotationGuidelineVersion}
                  onChange={(event) => setAnnotationGuidelineVersion(event.target.value)}
                  disabled={isRunning || isLoadingOptions}
                  className="w-full rounded-md border border-gray-300 px-3 py-2"
                >
                  <option value="">{t("batch.choose")}</option>
                  {availableAnnotationVersions.map((version) => (
                    <option key={`annotation-version-${version}`} value={version}>
                      {version}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                <span className="mb-1 block text-gray-700">{t("batch.minVersionOptional")}</span>
                <input
                  type="text"
                  value={annotationMinVersion}
                  onChange={(event) => setAnnotationMinVersion(event.target.value)}
                  disabled={isRunning}
                  className="w-full rounded-md border border-gray-300 px-3 py-2"
                />
              </label>
              <label className="text-sm">
                <span className="mb-1 block text-gray-700">{t("batch.topN")}</span>
                <input
                  type="number"
                  min={1}
                  value={annotationTopN}
                  onChange={(event) =>
                    setAnnotationTopN(Number.parseInt(event.target.value || "1", 10))
                  }
                  disabled={isRunning}
                  className="w-full rounded-md border border-gray-300 px-3 py-2"
                />
              </label>
              <label className="text-sm">
                <span className="mb-1 block text-gray-700">{t("batch.exampleLimit")}</span>
                <input
                  type="number"
                  min={1}
                  value={annotationExampleLimit}
                  onChange={(event) =>
                    setAnnotationExampleLimit(Number.parseInt(event.target.value || "1", 10))
                  }
                  disabled={isRunning}
                  className="w-full rounded-md border border-gray-300 px-3 py-2"
                />
              </label>
            </div>
          </section>

          <section className="mt-6 space-y-4 rounded-lg border border-gray-200 p-4">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-gray-700">
              {t("batch.ontology")}
              </h3>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
              <label className="text-sm">
                <span className="mb-1 block text-gray-700">{t("batch.model")}</span>
                <select
                  value={ontologyModel}
                  onChange={(event) => setOntologyModel(event.target.value)}
                  disabled={isRunning || isLoadingOptions}
                  className="w-full rounded-md border border-gray-300 px-3 py-2"
                >
                  <option value="">{t("batch.choose")}</option>
                  {ontologyModels.map((model) => (
                    <option key={`ontology-${model.input_name}`} value={model.input_name}>
                      {model.display_name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                <span className="mb-1 block text-gray-700">{t("batch.targetVersion")}</span>
                <select
                  value={ontologyRecordVersion}
                  onChange={(event) => setOntologyRecordVersion(event.target.value)}
                  disabled={isRunning || isLoadingOptions}
                  className="w-full rounded-md border border-gray-300 px-3 py-2"
                >
                  <option value="">{t("batch.choose")}</option>
                  {availableOntologyVersions.map((version) => (
                    <option key={`ontology-record-version-${version}`} value={version}>
                      {version}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                <span className="mb-1 block text-gray-700">{t("batch.contextVersion")}</span>
                <select
                  value={ontologyContextVersion}
                  onChange={(event) => setOntologyContextVersion(event.target.value)}
                  disabled={isRunning || isLoadingOptions}
                  className="w-full rounded-md border border-gray-300 px-3 py-2"
                >
                  <option value="">{t("batch.choose")}</option>
                  {availableOntologyVersions.map((version) => (
                    <option key={`ontology-context-version-${version}`} value={version}>
                      {version}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-sm">
                <span className="mb-1 block text-gray-700">{t("batch.minExampleVersion")}</span>
                <select
                  value={ontologyMinExampleVersion}
                  onChange={(event) => setOntologyMinExampleVersion(event.target.value)}
                  disabled={isRunning || isLoadingOptions}
                  className="w-full rounded-md border border-gray-300 px-3 py-2"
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
            <label className="block text-sm">
              <span className="mb-1 block text-gray-700">{t("batch.userInput")}</span>
              <textarea
                value={ontologyUserInput}
                onChange={(event) => setOntologyUserInput(event.target.value)}
                disabled={isRunning}
                className="h-24 w-full rounded-md border border-gray-300 px-3 py-2"
              />
            </label>
          </section>

          {(optionsError || runError) && (
            <div className="mt-6 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {optionsError || runError}
            </div>
          )}

          {isRunning && (
            <div className="mt-6 rounded-md border border-blue-200 bg-blue-50 px-3 py-2 text-sm text-blue-700">
              {t("batch.progress", { done: runResults.length, total: plannedIdsCount })}
              {activeRegestIds.length > 0 && (
                <>
                  {" "}
                  | {t("batch.active")}: <strong>{activeRegestIds.join(", ")}</strong>
                </>
              )}
            </div>
          )}

          {runResults.length > 0 && (
            <section className="mt-6 rounded-lg border border-gray-200 p-4">
              <div className="mb-3 flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold uppercase tracking-wide text-gray-700">
                  {t("batch.results")}
                </h3>
                <button
                  type="button"
                  onClick={handleExportResults}
                  className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50"
                >
                  {t("batch.exportJson")}
                </button>
              </div>
              <p className="mb-2 text-sm text-gray-600">
                {t("batch.summary", {
                  success: summary.success,
                  skipped: summary.skipped,
                  error: summary.error,
                })}
              </p>
              <div className="max-h-64 overflow-auto rounded-md border border-gray-200">
                <table className="min-w-full divide-y divide-gray-200 text-sm">
                  <thead className="bg-gray-50">
                    <tr>
                      <th className="px-3 py-2 text-left font-medium text-gray-700">{t("batch.statusRegest")}</th>
                      <th className="px-3 py-2 text-left font-medium text-gray-700">{t("batch.status")}</th>
                      <th className="px-3 py-2 text-left font-medium text-gray-700">{t("batch.duration")}</th>
                      <th className="px-3 py-2 text-left font-medium text-gray-700">{t("batch.message")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100 bg-white">
                    {runResults.map((item) => (
                      <tr key={`${item.regestId}-${item.startedAt}`}>
                        <td className="px-3 py-2 font-mono text-xs text-gray-800">{item.regestId}</td>
                        <td className="px-3 py-2">
                          <span
                            className={
                              item.status === "success"
                                ? "text-green-700"
                                : item.status === "skipped"
                                ? "text-amber-700"
                                : "text-red-700"
                            }
                          >
                            {t(`batch.statusValue.${item.status}`)}
                          </span>
                        </td>
                        <td className="px-3 py-2 text-gray-700">{item.durationSeconds}s</td>
                        <td className="px-3 py-2 text-gray-700">{item.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>

        <div className="flex items-center justify-end gap-3 border-t border-gray-200 px-6 py-4">
          <button
            type="button"
            onClick={onClose}
            disabled={isRunning}
            className="rounded-md border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {t("common.close")}
          </button>
          <button
            type="button"
            onClick={handleStartBatch}
            disabled={isRunning || isLoadingOptions}
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isRunning ? t("batch.running") : t("batch.start")}
          </button>
        </div>
      </div>
    </div>
  );
};

export default BatchE2EDialog;


