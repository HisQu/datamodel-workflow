import React, { useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";
import { createApiClient } from "../api/client";
import { DEFAULT_ONTOLOGY_USER_PROMPT } from "../config/defaultPrompts";
import { useGithubTags, normalizeTagVersion } from "../hooks/useGithubTags";
import { useModelCatalog } from "../hooks/useModelCatalog";
import { useOntologyGenerationState } from "../hooks/useOntologyGenerationState";
import { useWorkflowRunner } from "../hooks/useWorkflowRunner";
import {
  OntologyGeneratedData,
  OntologyGenerateStartResponse,
  OntologyProgressResponse,
} from "../types/ontologyContracts";
import ModalShell from "./ui/ModalShell";
import DialogSection from "./ui/DialogSection";

const FALLBACK_DEFAULT_MODEL = "gemini-2.5-pro";

interface OntologyGenerationDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  currentAnnotationVersion?: string;
  onGenerationSuccess?: (data: OntologyGeneratedData, version: string) => void;
}

const OntologyGenerationDialog: React.FC<OntologyGenerationDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  currentAnnotationVersion,
  onGenerationSuccess,
}) => {
  const { fetchJSON, accessToken } = useAuth();
  const { t } = useTranslation();
  const api = createApiClient(fetchJSON);
  const { runWorkflowWithEvents } = useWorkflowRunner();

  const {
    models: modelOptions,
    selectedModel,
    setSelectedModel,
    loading: modelsLoading,
    error: modelsError,
    reload: reloadModels,
  } = useModelCatalog({
    api,
    useCase: "ontology",
    noModelsError: t("ontologyGen.errors.noModels"),
    loadFailedError: t("ontologyGen.errors.modelsLoadFailed"),
    fallbackDefaultModel: FALLBACK_DEFAULT_MODEL,
  });

  const {
    tags: ontologyTags,
    loading: tagsLoading,
    reload: reloadTags,
  } = useGithubTags({
    api,
    kind: "ontology",
  });

  const latestOntologyVersion = normalizeTagVersion(ontologyTags[0]?.name || "");

  const {
    userPrompt,
    setUserPrompt,
    isGenerating,
    setIsGenerating,
    result,
    setResult,
    progress,
    setProgress,
    progressStep,
    setProgressStep,
    minExampleVersion,
    setMinExampleVersion,
    isMinExampleVersionDirty,
    setIsMinExampleVersionDirty,
    contextMode,
    setContextMode,
    contextCapabilities,
    setContextCapabilities,
    contextCapabilitiesLoading,
    setContextCapabilitiesLoading,
    contextCapabilitiesError,
    setContextCapabilitiesError,
    useOnlyExistingOntologyTerms,
    setUseOnlyExistingOntologyTerms,
    includeAnnotations,
    setIncludeAnnotations,
    resetGenerationState,
  } = useOntologyGenerationState({
    defaultPrompt: DEFAULT_ONTOLOGY_USER_PROMPT,
  });

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    void reloadTags();
    void reloadModels();
  }, [isOpen, reloadModels, reloadTags]);

  useEffect(() => {
    if (latestOntologyVersion && !isMinExampleVersionDirty) {
      setMinExampleVersion(latestOntologyVersion);
    }
  }, [isMinExampleVersionDirty, latestOntologyVersion, setMinExampleVersion]);

  const loadContextModeCapabilities = useCallback(async () => {
    if (!latestOntologyVersion || !selectedModel) {
      setContextCapabilities(null);
      setContextCapabilitiesError(null);
      return;
    }

    try {
      setContextCapabilitiesLoading(true);
      setContextCapabilitiesError(null);

      const response = await api.get<any>(
        `/api/ontology/context-mode-capabilities?model_name=${encodeURIComponent(
          selectedModel
        )}&ontology_version=${encodeURIComponent(latestOntologyVersion)}`
      );

      if (response?.success) {
        setContextCapabilities({
          can_use_full_ontology: Boolean(response.can_use_full_ontology),
          estimated_ontology_tokens: Number(response.estimated_ontology_tokens || 0),
          threshold_tokens: Number(response.threshold_tokens || 0),
          context_window_tokens:
            typeof response.context_window_tokens === "number"
              ? response.context_window_tokens
              : null,
          context_window_source:
            typeof response.context_window_source === "string"
              ? response.context_window_source
              : undefined,
          token_count_source:
            typeof response.token_count_source === "string"
              ? response.token_count_source
              : undefined,
          context_exceeded: Boolean(response.context_exceeded),
          show_overflow_warning: Boolean(response.show_overflow_warning),
          overflow_warning_message:
            typeof response.overflow_warning_message === "string"
              ? response.overflow_warning_message
              : null,
        });
      } else {
        setContextCapabilities(null);
        setContextCapabilitiesError(
          response?.message || t("ontologyGen.errors.contextCapabilitiesFailed")
        );
      }
    } catch (err) {
      setContextCapabilities(null);
      setContextCapabilitiesError(
        err instanceof Error ? err.message : t("ontologyGen.errors.contextCapabilitiesFailed")
      );
    } finally {
      setContextCapabilitiesLoading(false);
    }
  }, [
    api,
    latestOntologyVersion,
    selectedModel,
    setContextCapabilities,
    setContextCapabilitiesError,
    setContextCapabilitiesLoading,
    t,
  ]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    void loadContextModeCapabilities();
  }, [isOpen, loadContextModeCapabilities]);

  const handleClose = () => {
    resetGenerationState(latestOntologyVersion);
    onClose();
  };

  const tryRecoverCompletedReview = useCallback(
    async (sessionId: string): Promise<boolean> => {
      try {
        const progressResponse = await api.get<OntologyProgressResponse>(
          `/api/ontology/progress/${sessionId}`
        );
        const terminalResult = progressResponse?.result;
        if (progressResponse?.success && terminalResult?.success && terminalResult?.data) {
          setResult({
            success: true,
            message: t("ontologyGen.success.openReview"),
          });
          onGenerationSuccess?.(terminalResult.data, latestOntologyVersion);
          return true;
        }
      } catch (progressRecoveryError) {
        console.warn("Ontology progress recovery probe failed:", progressRecoveryError);
      }

      try {
        const reviewResponse = await api.post<any>("/api/ontology/review", {
          regest_id: regestId,
          version: latestOntologyVersion,
        });

        if (reviewResponse?.success) {
          setResult({
            success: true,
            message: t("ontologyGen.success.openReview"),
          });
          if (reviewResponse?.data) {
            onGenerationSuccess?.(reviewResponse.data, latestOntologyVersion);
          }
          return true;
        }
      } catch (recoveryError) {
        console.warn("Ontology review recovery probe failed:", recoveryError);
      }

      return false;
    },
    [api, latestOntologyVersion, onGenerationSuccess, regestId, setResult, t]
  );

  const handleGenerate = async () => {
    if (!selectedModel) {
      setResult({ success: false, message: t("ontologyGen.errors.modelRequired") });
      return;
    }

    if (includeAnnotations && !currentAnnotationVersion) {
      setResult({ success: false, message: t("ontologyGen.errors.annotationRequired") });
      return;
    }

    if (!latestOntologyVersion) {
      setResult({ success: false, message: t("ontologyGen.errors.noOntologyVersion") });
      return;
    }

    try {
      setIsGenerating(true);
      setResult(null);
      setProgress(0);
      setProgressStep(t("ontologyGen.progress.starting"));

      const requestBody = {
        regest_id: regestId,
        version: latestOntologyVersion,
        annotation_version: includeAnnotations ? currentAnnotationVersion || "" : "",
        ontology_version: latestOntologyVersion,
        user_input: userPrompt,
        min_example_version: minExampleVersion,
        model_name: selectedModel,
        context_mode: contextMode,
        use_only_existing_ontology_terms: useOnlyExistingOntologyTerms,
        include_annotations: includeAnnotations,
      };

      const startRequestAbortController = new AbortController();
      const startRequestTimeout = window.setTimeout(() => {
        startRequestAbortController.abort();
      }, 90_000);

      const response = await api
        .post<OntologyGenerateStartResponse>("/api/ontology/generate", requestBody, {
          signal: startRequestAbortController.signal,
        })
        .finally(() => {
          window.clearTimeout(startRequestTimeout);
        });

      if (!response?.success || !response.session_id) {
        setResult({
          success: false,
          message: response?.message || t("ontologyGen.errors.startFailed"),
        });
        return;
      }

      let pipelineResult: OntologyProgressResponse["result"] | null = null;
      try {
        pipelineResult = await runWorkflowWithEvents<OntologyProgressResponse["result"]>({
          kind: "ontology",
          sessionId: response.session_id,
          accessToken,
          fetchJSON,
          fetchProgress: () => api.get<any>(`/api/ontology/progress/${response.session_id}`),
          waitLiveStepLabel: t("ontologyGen.progress.waitLive"),
          processingStepLabel: t("ontologyGen.progress.processing"),
          onProgress: (step, percent0to100) => {
            setProgress(percent0to100);
            setProgressStep(step);
          },
          maxUnchangedRetries: 240,
        });
      } catch (pollError) {
        const pollMessage =
          pollError instanceof Error ? pollError.message.toLowerCase() : "";
        const isRecoverablePollingError =
          pollMessage.includes("stalled") ||
          pollMessage.includes("session lost") ||
          pollMessage.includes("expired") ||
          pollMessage.includes("completed but no result");

        if (isRecoverablePollingError && (await tryRecoverCompletedReview(response.session_id))) {
          return;
        }

        throw pollError;
      }

      if (pipelineResult?.success && !pipelineResult.data) {
        const recovered = await tryRecoverCompletedReview(response.session_id);
        if (recovered) {
          return;
        }
      }

      if (pipelineResult?.success) {
        setResult({
          success: true,
          message: pipelineResult.message || t("ontologyGen.success.created"),
        });
        if (pipelineResult.data) {
          onGenerationSuccess?.(pipelineResult.data, latestOntologyVersion);
        }
        return;
      }

      setResult({
        success: false,
        message: pipelineResult?.message || t("ontologyGen.errors.pipelineFailed"),
      });
    } catch (err) {
      const isAbortError =
        err instanceof Error &&
        (err.name === "AbortError" || err.message.toLowerCase().includes("aborted"));
      setResult({
        success: false,
        message: isAbortError
          ? t("ontologyGen.errors.startTimeout")
          : err instanceof Error
            ? err.message
            : t("ontologyGen.errors.unknown"),
      });
    } finally {
      setIsGenerating(false);
    }
  };

  if (!isOpen) {
    return null;
  }

  return (
    <ModalShell
      title={t("ontologyGen.title")}
      onClose={handleClose}
      closeDisabled={isGenerating}
      size="2xl"
      bodyClassName="flex-1 space-y-6 overflow-y-auto px-6 py-4"
      footer={
        <div className="flex justify-end space-x-3">
          <button
            type="button"
            onClick={handleClose}
            disabled={isGenerating}
            className={`rounded-md border border-gray-300 px-4 py-2 text-sm font-medium ${
              isGenerating
                ? "cursor-not-allowed bg-gray-100 text-gray-400"
                : "bg-white text-gray-700 hover:bg-gray-50"
            }`}
          >
            {result ? t("common.close") : t("common.cancel")}
          </button>
          {(!result || !result.success) && (
            <button
              type="button"
              onClick={handleGenerate}
              disabled={
                isGenerating ||
                (includeAnnotations && !currentAnnotationVersion) ||
                !selectedModel ||
                !latestOntologyVersion ||
                !userPrompt.trim() ||
                tagsLoading
              }
              className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
                isGenerating ||
                (includeAnnotations && !currentAnnotationVersion) ||
                !selectedModel ||
                !latestOntologyVersion ||
                !userPrompt.trim() ||
                tagsLoading
                  ? "cursor-not-allowed bg-gray-400"
                  : "bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
              }`}
            >
              {isGenerating ? t("ontologyGen.generating") : t("ontologyGen.generate")}
            </button>
          )}
        </div>
      }
    >
      <DialogSection title={t("ontologyGen.explanation")}> 
        {includeAnnotations && !currentAnnotationVersion && (
          <div className="rounded-md border border-red-200 bg-red-50 p-4">
            <p className="text-sm font-medium text-red-800">
              {t("ontologyGen.validation.noAnnotationTitle")}
            </p>
            <p className="mt-1 text-sm text-red-700">{t("ontologyGen.validation.noAnnotationBody")}</p>
          </div>
        )}
      </DialogSection>

      <div>
        <label className="mb-1 block text-sm font-medium text-gray-700">{t("ontologyGen.regestId")}</label>
        <div className="rounded-md border border-gray-300 bg-gray-50 px-3 py-2 text-sm text-gray-900">
          {regestId}
        </div>
      </div>

      <div>
        <label htmlFor="model-select" className="mb-2 block text-sm font-medium text-gray-700">
          {t("ontologyGen.model")}
        </label>
        <select
          id="model-select"
          value={selectedModel}
          onChange={(e) => setSelectedModel(e.target.value)}
          disabled={isGenerating || !!result?.success || modelsLoading || modelOptions.length === 0}
          className="block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:cursor-not-allowed disabled:bg-gray-100"
        >
          {modelOptions.map((model) => (
            <option key={model.input_name} value={model.input_name}>
              {model.display_name}
            </option>
          ))}
        </select>
        {modelsLoading && <p className="mt-1 text-xs text-gray-500">{t("ontologyGen.loadingModels")}</p>}
        {!modelsLoading && modelsError && <p className="mt-1 text-xs text-red-700">{modelsError}</p>}
      </div>

      <div className="rounded-md border border-gray-200 bg-gray-50 p-3">
        <label className="flex items-center gap-2 text-sm font-medium text-gray-700">
          <input
            type="checkbox"
            checked={contextMode === "full_ontology"}
            onChange={(e) => setContextMode(e.target.checked ? "full_ontology" : "rag")}
            disabled={isGenerating || !!result?.success || contextCapabilitiesLoading}
          />
          {t("ontologyGen.fullContextToggle")}
        </label>
        <p className="mt-1 text-xs text-gray-600">{t("ontologyGen.fullContextHint")}</p>
        {contextCapabilitiesLoading && (
          <p className="mt-1 text-xs text-gray-500">{t("ontologyGen.loadingContextCapabilities")}</p>
        )}
        {!contextCapabilitiesLoading && contextCapabilitiesError && (
          <p className="mt-1 text-xs text-red-700">{contextCapabilitiesError}</p>
        )}
        {!contextCapabilitiesLoading && contextCapabilities && (
          <p className="mt-1 text-xs text-gray-600">
            {t("ontologyGen.contextEstimate", {
              estimated: contextCapabilities.estimated_ontology_tokens.toLocaleString(),
              threshold: contextCapabilities.threshold_tokens.toLocaleString(),
              window: contextCapabilities.context_window_tokens
                ? contextCapabilities.context_window_tokens.toLocaleString()
                : null,
            })}
          </p>
        )}
      </div>

      <div className="rounded-md border border-gray-200 bg-gray-50 p-3">
        <label className="flex items-center gap-2 text-sm font-medium text-gray-700">
          <input
            type="checkbox"
            checked={includeAnnotations}
            onChange={(e) => setIncludeAnnotations(e.target.checked)}
            disabled={isGenerating || !!result?.success}
          />
          {t("ontologyGen.includeAnnotations")}
        </label>
        <p className="mt-1 text-xs text-gray-600">{t("ontologyGen.includeAnnotationsHint")}</p>
      </div>

      <div className="rounded-md border border-gray-200 bg-gray-50 p-3">
        <label className="flex items-center gap-2 text-sm font-medium text-gray-700">
          <input
            type="checkbox"
            checked={useOnlyExistingOntologyTerms}
            onChange={(e) => setUseOnlyExistingOntologyTerms(e.target.checked)}
            disabled={isGenerating || !!result?.success}
          />
          {t("ontologyGen.onlyExistingTerms")}
        </label>
        <p className="mt-1 text-xs text-gray-600">{t("ontologyGen.onlyExistingTermsHint")}</p>
      </div>

      {contextMode === "full_ontology" &&
        contextCapabilities &&
        (contextCapabilities.show_overflow_warning ||
          contextCapabilities.context_exceeded ||
          !contextCapabilities.can_use_full_ontology ||
          !!contextCapabilities.overflow_warning_message) && (
          <div className="rounded-md border border-amber-200 bg-amber-50 p-3">
            {contextCapabilities.overflow_warning_message && (
              <p className="text-xs text-amber-800">{contextCapabilities.overflow_warning_message}</p>
            )}
            {!contextCapabilities.can_use_full_ontology && (
              <p className="mt-1 text-xs text-amber-800">{t("ontologyGen.warningContextSize")}</p>
            )}
          </div>
        )}

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="mb-2 block text-sm font-medium text-gray-700">
            {t("ontologyGen.ontologyVersionLatest")}
          </label>
          <div className="rounded-md border border-gray-300 bg-gray-50 px-3 py-2 text-sm text-gray-900">
            {tagsLoading ? t("common.loading") : latestOntologyVersion || t("ontologyGen.noVersion")}
          </div>
          <p className="mt-1 text-xs text-gray-500">{t("ontologyGen.latestVersionHint")}</p>
        </div>

        <div>
          <label htmlFor="min-version-input" className="mb-2 block text-sm font-medium text-gray-700">
            {t("ontologyGen.minExampleVersion")}
          </label>
          <input
            id="min-version-input"
            type="text"
            value={minExampleVersion}
            onChange={(e) => {
              setMinExampleVersion(e.target.value);
              setIsMinExampleVersionDirty(true);
            }}
            disabled={isGenerating || !!result?.success}
            placeholder={t("ontologyGen.minExamplePlaceholder")}
            className="block w-full rounded-md border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:cursor-not-allowed disabled:bg-gray-100"
          />
          <p className="mt-1 text-xs text-gray-500">{t("ontologyGen.minExampleHint")}</p>
        </div>
      </div>

      <div>
        <label htmlFor="user-prompt" className="mb-2 block text-sm font-medium text-gray-700">
          {t("ontologyGen.userPrompt")} <span className="text-red-500">*</span>
        </label>
        <textarea
          id="user-prompt"
          value={userPrompt}
          onChange={(e) => setUserPrompt(e.target.value)}
          disabled={isGenerating || !!result?.success}
          placeholder={t("ontologyGen.userPromptPlaceholder")}
          rows={6}
          className="block w-full rounded-md border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:cursor-not-allowed disabled:bg-gray-100"
        />
        <p className="mt-1 text-xs text-gray-500">{t("ontologyGen.userPromptHint")}</p>
      </div>

      {isGenerating && !result && (
        <div className="mt-4">
          <div className="mb-2 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <svg
                className="h-4 w-4 animate-spin text-blue-600"
                xmlns="http://www.w3.org/2000/svg"
                fill="none"
                viewBox="0 0 24 24"
              >
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path
                  className="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                />
              </svg>
              <span className="text-sm font-medium text-gray-700">
                {progressStep || t("ontologyGen.progress.starting")}
              </span>
            </div>
            <span className="text-sm font-medium text-gray-700">{Math.round(progress)}%</span>
          </div>
          <div className="h-2 w-full rounded-full bg-gray-200">
            <div
              className="h-2 rounded-full bg-blue-600 transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {result && (
        <div
          className={`rounded-md p-4 ${
            result.success ? "border border-green-200 bg-green-50" : "border border-red-200 bg-red-50"
          }`}
        >
          <p className={`text-sm font-medium ${result.success ? "text-green-800" : "text-red-800"}`}>
            {result.success ? t("ontologyGen.result.success") : t("ontologyGen.result.error")}
          </p>
          <p className={`mt-1 text-sm ${result.success ? "text-green-700" : "text-red-700"}`}>
            {result.message}
          </p>
        </div>
      )}
    </ModalShell>
  );
};

export default OntologyGenerationDialog;
