import { ApiClient } from "../../api/client";
import { ApiError } from "../../utils/apiError";
import { ExistingDataPolicy, RunResultItem } from "../../hooks/useBatchE2EState";
import { pollProgressUntilComplete, ProgressResponse } from "../../utils/progressPolling";
import type { Dispatch, SetStateAction } from "react";

interface TranslationFn {
  (key: string, options?: Record<string, unknown>): string;
}

interface ValidateBatchRunParams {
  ids: string[];
  annotationModel: string;
  annotationProvider: string;
  ontologyModel: string;
  ontologyProvider: string;
  annotationGuidelineVersion: string;
  ontologyRecordVersion: string;
  ontologyContextVersion: string;
  ontologyMinExampleVersion: string;
  ontologyUserInput: string;
  annotationTopN: number;
  annotationExampleLimit: number;
  parallelWorkers: number;
  startDelayMs: number;
  t: TranslationFn;
}

interface RunBatchE2EParams {
  api: ApiClient;
  t: TranslationFn;
  localizeBackendMessage: (rawMessage?: string) => string | null;
  parsedIds: string[];
  workers: number;
  startDelayMs: number;
  annotationModel: string;
  annotationProvider: string;
  annotationGuidelineVersion: string;
  annotationMinVersion: string;
  annotationTopN: number;
  annotationExampleLimit: number;
  ontologyRecordVersion: string;
  ontologyContextVersion: string;
  ontologyUserInput: string;
  ontologyMinExampleVersion: string;
  ontologyModel: string;
  ontologyProvider: string;
  ontologyContextMode: "rag" | "full_ontology";
  useOnlyExistingTerms: boolean;
  allowTextInterpretation: boolean;
  includeAnnotations: boolean;
  persistDebugOutput: boolean;
  existingDataPolicy: ExistingDataPolicy;
  branch: string;
  setActiveRegestIds: Dispatch<SetStateAction<string[]>>;
  setRunResults: Dispatch<SetStateAction<RunResultItem[]>>;
}

interface E2ERunResultPayload {
  success?: boolean;
  message?: string;
  reused_existing_data?: boolean;
}

interface E2EProgressMetadata {
  phase?: string;
  worker_sessions?: {
    annotation_session_id?: string | null;
    ontology_session_id?: string | null;
  };
}

type E2EProgressResponse = ProgressResponse<E2ERunResultPayload> & {
  metadata?: E2EProgressMetadata;
};

interface BatchReportConfig {
  includeAnnotations: boolean;
  useOnlyExistingTerms: boolean;
  allowTextInterpretation: boolean;
  persistDebugOutput: boolean;
  existingDataPolicy: ExistingDataPolicy;
  parallelWorkers: number;
  startDelayMs: number;
  annotationModel: string;
  annotationProvider: string;
  annotationGuidelineVersion: string;
  annotationMinVersion: string;
  annotationTopN: number;
  annotationExampleLimit: number;
  ontologyModel: string;
  ontologyProvider: string;
  ontologyRecordVersion: string;
  ontologyContextVersion: string;
  ontologyMinExampleVersion: string;
  ontologyContextMode: "rag" | "full_ontology";
  branch: string;
}

interface RegestExportResponseLike {
  requested_count: number;
  found_count: number;
  missing_regest_ids: string[];
  items: Array<Record<string, unknown>>;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

function normalizePercent0to100(percent?: number): number {
  if (typeof percent !== "number" || !Number.isFinite(percent)) {
    return 0;
  }
  const scaled = percent > 1 ? percent : percent * 100;
  if (scaled < 0) {
    return 0;
  }
  if (scaled > 100) {
    return 100;
  }
  return scaled;
}

export function validateBatchRun({
  ids,
  annotationModel,
  annotationProvider,
  ontologyModel,
  ontologyProvider,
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
}: ValidateBatchRunParams): string | null {
  if (ids.length === 0) {
    return t("batch.validation.idsRequired");
  }
  if (!annotationModel || !annotationProvider) {
    return t("batch.validation.annotationModelRequired");
  }
  if (!ontologyModel || !ontologyProvider) {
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
}

export async function runBatchE2E({
  api,
  t,
  localizeBackendMessage,
  parsedIds,
  workers,
  startDelayMs,
  annotationModel,
  annotationProvider,
  annotationGuidelineVersion,
  annotationMinVersion,
  annotationTopN,
  annotationExampleLimit,
  ontologyRecordVersion,
  ontologyContextVersion,
  ontologyUserInput,
  ontologyMinExampleVersion,
  ontologyModel,
  ontologyProvider,
  ontologyContextMode,
  useOnlyExistingTerms,
  allowTextInterpretation,
  includeAnnotations,
  persistDebugOutput,
  existingDataPolicy,
  branch,
  setActiveRegestIds,
  setRunResults,
}: RunBatchE2EParams): Promise<void> {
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
    const nextResults = orderedResults
      .filter((entry): entry is RunResultItem => Boolean(entry))
      .sort((left, right) => left.order - right.order);
    setRunResults(nextResults);
  };

  const runSingle = async (order: number, regestId: string) => {
    await reserveNextStartSlot();
    setActiveRegestIds((previous) => [...previous, regestId]);

    const startedAt = new Date();
    const startedPerf = performance.now();
    const startedAtIso = startedAt.toISOString();

    let activePhase: RunResultItem["activePhase"] = includeAnnotations ? "annotation" : "ontology";
    let activePhasePercent = 0;
    let activePhaseStep = t("batch.running");
    let annotationSessionId: string | null = null;
    let ontologySessionId: string | null = null;

    const payload = {
      regest_id: regestId,
      branch,
      annotation: {
        model: annotationModel,
        provider: annotationProvider,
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
        provider: ontologyProvider,
        context_mode: ontologyContextMode,
        use_only_existing_ontology_terms: useOnlyExistingTerms,
        allow_text_interpretation: allowTextInterpretation,
        include_annotations: includeAnnotations,
      },
      persist_debug_output: persistDebugOutput,
      existing_data_policy: existingDataPolicy,
    };

    const pushRunningResult = () => {
      upsertResult({
        order,
        regestId,
        version: ontologyRecordVersion,
        status: "running",
        message: t("batch.running"),
        startedAt: startedAtIso,
        finishedAt: startedAtIso,
        durationSeconds: Number(((performance.now() - startedPerf) / 1000).toFixed(3)),
        activePhase,
        activePhasePercent,
        activePhaseStep,
      });
    };

    try {
      pushRunningResult();

      const startResponse = await api.post<{ success?: boolean; message?: string; session_id?: string }>(
        "/api/workflow/e2e/run/start",
        payload
      );
      const sessionId = String(startResponse?.session_id || "").trim();
      if (!sessionId) {
        throw new Error("E2E start did not return a valid session id.");
      }

      const response = await pollProgressUntilComplete<E2ERunResultPayload>({
        fetchProgress: async () => {
          const e2eProgress = await api.get<E2EProgressResponse>(
            `/api/workflow/e2e/progress/${encodeURIComponent(sessionId)}`
          );

          const metadata = e2eProgress?.metadata;
          const workerSessions = metadata?.worker_sessions;
          const annotationCandidate = String(workerSessions?.annotation_session_id || "").trim();
          const ontologyCandidate = String(workerSessions?.ontology_session_id || "").trim();
          if (annotationCandidate) {
            annotationSessionId = annotationCandidate;
          }
          if (ontologyCandidate) {
            ontologySessionId = ontologyCandidate;
          }

          const phase = metadata?.phase;
          if (phase === "annotation" || phase === "ontology") {
            activePhase = phase;
          } else if (ontologySessionId) {
            activePhase = "ontology";
          } else if (annotationSessionId || includeAnnotations) {
            activePhase = "annotation";
          } else {
            activePhase = "ontology";
          }

          const e2ePercent = normalizePercent0to100(e2eProgress?.percent);
          activePhaseStep = e2eProgress?.step || t("batch.running");
          if (activePhase === "annotation") {
            activePhasePercent = Math.min(100, e2ePercent * 2);
          } else {
            activePhasePercent = Math.max(0, Math.min(100, (e2ePercent - 50) * 2));
          }

          if (activePhase === "annotation" && annotationSessionId) {
            try {
              const annotationProgress = await api.get<ProgressResponse<any>>(
                `/api/ner/progress/${encodeURIComponent(annotationSessionId)}`
              );
              if (annotationProgress?.success) {
                activePhaseStep = annotationProgress.step || activePhaseStep;
                activePhasePercent = normalizePercent0to100(annotationProgress.percent);
              }
            } catch {
              // Keep the parent-session fallback when child progress is temporarily unavailable.
            }
          } else if (activePhase === "ontology" && ontologySessionId) {
            try {
              const ontologyProgress = await api.get<ProgressResponse<any>>(
                `/api/ontology/progress/${encodeURIComponent(ontologySessionId)}`
              );
              if (ontologyProgress?.success) {
                activePhaseStep = ontologyProgress.step || activePhaseStep;
                activePhasePercent = normalizePercent0to100(ontologyProgress.percent);
              }
            } catch {
              // Keep the parent-session fallback when child progress is temporarily unavailable.
            }
          }

          pushRunningResult();
          return e2eProgress;
        },
      });

      const isSuccess = Boolean(response?.success);
      const reused = Boolean(response?.reused_existing_data);
      const status: RunResultItem["status"] = isSuccess ? (reused ? "skipped" : "success") : "error";

      upsertResult({
        order,
        regestId,
        version: ontologyRecordVersion,
        status,
        message:
          localizeBackendMessage(response?.message) ||
          (isSuccess ? t("batch.statusValue.success") : t("common.errorUnknown")),
        startedAt: startedAtIso,
        finishedAt: new Date().toISOString(),
        durationSeconds: Number(((performance.now() - startedPerf) / 1000).toFixed(3)),
        activePhase: null,
        activePhasePercent: undefined,
        activePhaseStep: undefined,
      });
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        upsertResult({
          order,
          regestId,
          version: ontologyRecordVersion,
          status: "skipped",
          message: localizeBackendMessage(error.message) || t("batch.statusValue.skipped"),
          startedAt: startedAtIso,
          finishedAt: new Date().toISOString(),
          durationSeconds: Number(((performance.now() - startedPerf) / 1000).toFixed(3)),
          activePhase: null,
          activePhasePercent: undefined,
          activePhaseStep: undefined,
        });
      } else {
        upsertResult({
          order,
          regestId,
          version: ontologyRecordVersion,
          status: "error",
          message: error instanceof Error ? error.message : t("common.errorUnknown"),
          startedAt: startedAtIso,
          finishedAt: new Date().toISOString(),
          durationSeconds: Number(((performance.now() - startedPerf) / 1000).toFixed(3)),
          activePhase: null,
          activePhasePercent: undefined,
          activePhaseStep: undefined,
        });
      }
    } finally {
      setActiveRegestIds((previous) => previous.filter((id) => id !== regestId));
    }
  };

  const runWorker = async () => {
    while (true) {
      const currentIndex = nextIndex;
      if (currentIndex >= parsedIds.length) {
        return;
      }
      nextIndex += 1;
      await runSingle(currentIndex, parsedIds[currentIndex]);
    }
  };

  await Promise.all(Array.from({ length: workers }, () => runWorker()));
}

export function createBatchReportPayload(
  summary: { success: number; skipped: number; error: number },
  runResults: RunResultItem[],
  config: BatchReportConfig
) {
  return {
    created_at: new Date().toISOString(),
    total: runResults.length,
    success: summary.success,
    skipped: summary.skipped,
    error: summary.error,
    configuration: {
      include_annotations: config.includeAnnotations,
      use_only_existing_ontology_terms: config.useOnlyExistingTerms,
      allow_text_interpretation: config.allowTextInterpretation,
      persist_debug_output: config.persistDebugOutput,
      existing_data_policy: config.existingDataPolicy,
      parallel_workers: config.parallelWorkers,
      start_delay_ms: config.startDelayMs,
      annotation_model: config.annotationModel,
      annotation_provider: config.annotationProvider,
      annotation_guideline_version: config.annotationGuidelineVersion,
      annotation_min_version: config.annotationMinVersion || null,
      annotation_top_n: config.annotationTopN,
      annotation_example_limit: config.annotationExampleLimit,
      ontology_model: config.ontologyModel,
      ontology_provider: config.ontologyProvider,
      ontology_record_version: config.ontologyRecordVersion,
      ontology_context_version: config.ontologyContextVersion,
      ontology_min_example_version: config.ontologyMinExampleVersion,
      ontology_context_mode: config.ontologyContextMode,
      branch: config.branch,
    },
    results: runResults,
  };
}

function normalizeRegestId(value: unknown): string | null {
  if (typeof value !== "string" && typeof value !== "number") {
    return null;
  }
  const raw = String(value).trim();
  if (!raw) {
    return null;
  }
  const prefixedMatch = raw.match(/^(\d{4,})/);
  if (prefixedMatch?.[1]) {
    return prefixedMatch[1];
  }
  return raw.split("_")[0] || null;
}

function resolveRecordRegestId(item: Record<string, unknown>): string | null {
  const directCandidates = [
    item.regest_id,
    item.regestId,
    item.original_id,
    item.originalId,
    item.id,
  ];

  for (const candidate of directCandidates) {
    const normalized = normalizeRegestId(candidate);
    if (normalized) {
      return normalized;
    }
  }

  const metadata =
    typeof item.metadata === "object" && item.metadata !== null
      ? (item.metadata as Record<string, unknown>)
      : null;
  if (metadata) {
    const normalized = normalizeRegestId(metadata.id ?? metadata.regest_id ?? metadata.regestId);
    if (normalized) {
      return normalized;
    }
  }

  return null;
}

export function createSemanticBatchExportPayload(
  reportPayload: ReturnType<typeof createBatchReportPayload>,
  regestExport: RegestExportResponseLike
) {
  const itemsByRegestId: Record<string, Array<Record<string, unknown>>> = {};
  const unmatchedItems: Array<Record<string, unknown>> = [];

  regestExport.items.forEach((item) => {
    const regestId = resolveRecordRegestId(item);
    if (!regestId) {
      unmatchedItems.push(item);
      return;
    }
    if (!itemsByRegestId[regestId]) {
      itemsByRegestId[regestId] = [];
    }
    itemsByRegestId[regestId].push(item);
  });

  const regestIndex = reportPayload.results.map((result) => {
    const exportedRecords = itemsByRegestId[result.regestId]?.length || 0;
    return {
      order: result.order,
      regest_id: result.regestId,
      status: result.status,
      duration_seconds: result.durationSeconds,
      message: result.message,
      started_at: result.startedAt,
      finished_at: result.finishedAt,
      exported_records: exportedRecords,
      exported: exportedRecords > 0,
    };
  });

  return {
    exported_at: new Date().toISOString(),
    format: {
      name: "batch_e2e_export",
      version: 2,
    },
    overview: {
      requested_regests: regestExport.requested_count,
      found_regests: regestExport.found_count,
      missing_regests: regestExport.missing_regest_ids.length,
      batch_total: reportPayload.total,
      batch_success: reportPayload.success,
      batch_skipped: reportPayload.skipped,
      batch_error: reportPayload.error,
      unmatched_export_items: unmatchedItems.length,
    },
    readable_summary: [
      `Batch run: ${reportPayload.total} total (${reportPayload.success} success, ${reportPayload.skipped} skipped, ${reportPayload.error} error)`,
      `Regest export: ${regestExport.found_count}/${regestExport.requested_count} found`,
      `Missing regests: ${
        regestExport.missing_regest_ids.length > 0 ? regestExport.missing_regest_ids.join(", ") : "none"
      }`,
      `Unmatched export items: ${unmatchedItems.length}`,
    ],
    batch_report: reportPayload,
    regest_index: regestIndex,
    regest_export: {
      requested_count: regestExport.requested_count,
      found_count: regestExport.found_count,
      missing_regest_ids: regestExport.missing_regest_ids,
      items_by_regest_id: itemsByRegestId,
      unmatched_items: unmatchedItems,
    },
  };
}
