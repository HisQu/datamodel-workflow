import React, { useState, useEffect, useCallback } from "react";
import { XMarkIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import { pollProgressUntilComplete } from "../utils/progressPolling";
import { waitForWorkflowTerminalEvent } from "../utils/workflowEvents";
import {
  ContextMode,
  ContextModeCapabilities,
  OntologyGeneratedData,
  OntologyGenerateStartResponse,
  OntologyProgressResponse,
} from "../types/ontologyContracts";
import { ModelCatalogEntry, ModelCatalogResponse } from "../types/modelCatalog";
import { DEFAULT_ONTOLOGY_USER_PROMPT } from "../config/defaultPrompts";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname) ? "http://localhost:8000" : "";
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
  
  const [selectedModel, setSelectedModel] = useState("");
  const [modelOptions, setModelOptions] = useState<ModelCatalogEntry[]>([]);
  const [modelsLoading, setModelsLoading] = useState(false);
  const [modelsError, setModelsError] = useState<string | null>(null);
  const [latestOntologyVersion, setLatestOntologyVersion] = useState("");
  const [userPrompt, setUserPrompt] = useState(DEFAULT_ONTOLOGY_USER_PROMPT);
  
  const [tagsLoading, setTagsLoading] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [result, setResult] = useState<{ success: boolean; message: string } | null>(null);

  const [progress, setProgress] = useState(0);
  const [progressStep, setProgressStep] = useState("");
  const [minExampleVersion, setMinExampleVersion] = useState("");
  const [isMinExampleVersionDirty, setIsMinExampleVersionDirty] = useState(false);
  const [contextMode, setContextMode] = useState<ContextMode>("rag");
  const [contextCapabilities, setContextCapabilities] = useState<ContextModeCapabilities | null>(null);
  const [contextCapabilitiesLoading, setContextCapabilitiesLoading] = useState(false);
  const [contextCapabilitiesError, setContextCapabilitiesError] = useState<string | null>(null);
  const [useOnlyExistingOntologyTerms, setUseOnlyExistingOntologyTerms] = useState(false);
  const [includeAnnotations, setIncludeAnnotations] = useState(true);

  const loadLatestOntologyVersion = useCallback(async () => {
    try {
      setTagsLoading(true);
      const data = await fetchJSON(`${API_BASE}/api/github_ontology/tags`);
      if (data.success && data.tags && data.tags.length > 0) {
        // Always use the latest version (first tag)
        const latestTag = data.tags[0].name;
        const versionNumber = latestTag.startsWith('v') ? latestTag.substring(1) : latestTag;
        setLatestOntologyVersion(versionNumber);
      }
    } catch (err) {
      console.error("Error loading ontology tags:", err);
    } finally {
      setTagsLoading(false);
    }
  }, [fetchJSON]);

  useEffect(() => {
    if (isOpen) {
      loadLatestOntologyVersion();
    }
  }, [isOpen, loadLatestOntologyVersion]);

  const loadModelCatalog = useCallback(async () => {
    try {
      setModelsLoading(true);
      setModelsError(null);
      const data = await fetchJSON<ModelCatalogResponse>(
        `${API_BASE}/api/models/catalog?use_case=ontology`
      );
      const models = Array.isArray(data?.models) ? data.models : [];
      setModelOptions(models);

      if (models.length === 0) {
        setSelectedModel("");
        setModelsError(t("ontologyGen.errors.noModels"));
        return;
      }

      const requestedDefault = data?.default_model || FALLBACK_DEFAULT_MODEL;
      setSelectedModel((previousValue) => {
        if (models.some((item) => item.input_name === previousValue)) {
          return previousValue;
        }
        if (models.some((item) => item.input_name === requestedDefault)) {
          return requestedDefault;
        }
        return models[0].input_name;
      });
    } catch (err) {
      setModelOptions([]);
      setSelectedModel("");
      setModelsError(
        err instanceof Error ? err.message : t("ontologyGen.errors.modelsLoadFailed")
      );
    } finally {
      setModelsLoading(false);
    }
  }, [fetchJSON, t]);

  useEffect(() => {
    if (isOpen) {
      void loadModelCatalog();
    }
  }, [isOpen, loadModelCatalog]);

  useEffect(() => {
    if (latestOntologyVersion && !isMinExampleVersionDirty) {
      setMinExampleVersion(latestOntologyVersion);
    }
  }, [latestOntologyVersion, isMinExampleVersionDirty]);

  const loadContextModeCapabilities = useCallback(async () => {
    if (!latestOntologyVersion || !selectedModel) {
      setContextCapabilities(null);
      setContextCapabilitiesError(null);
      return;
    }

    try {
      setContextCapabilitiesLoading(true);
      setContextCapabilitiesError(null);
      const response = await fetchJSON(
        `${API_BASE}/api/ontology/context-mode-capabilities?model_name=${encodeURIComponent(selectedModel)}&ontology_version=${encodeURIComponent(latestOntologyVersion)}`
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
  }, [fetchJSON, latestOntologyVersion, selectedModel, t]);

  useEffect(() => {
    if (isOpen) {
      void loadContextModeCapabilities();
    }
  }, [isOpen, loadContextModeCapabilities]);

  const handleGenerate = async () => {
    if (!selectedModel) {
      setResult({
        success: false,
        message: t("ontologyGen.errors.modelRequired"),
      });
      return;
    }

    if (includeAnnotations && !currentAnnotationVersion) {
      setResult({
        success: false,
        message: t("ontologyGen.errors.annotationRequired"),
      });
      return;
    }

    if (!latestOntologyVersion) {
      setResult({
        success: false,
        message: t("ontologyGen.errors.noOntologyVersion"),
      });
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
        annotation_version: includeAnnotations ? (currentAnnotationVersion || "") : "",
        ontology_version: latestOntologyVersion,
        user_input: userPrompt,
        min_example_version: minExampleVersion,
        model_name: selectedModel,
        context_mode: contextMode,
        use_only_existing_ontology_terms: useOnlyExistingOntologyTerms,
        include_annotations: includeAnnotations,
      };

      console.log("Sending ontology generation request:", requestBody);

      const startRequestAbortController = new AbortController();
      const startRequestTimeout = window.setTimeout(() => {
        startRequestAbortController.abort();
      }, 90_000);

      const response = await fetchJSON<OntologyGenerateStartResponse>(`${API_BASE}/api/ontology/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody),
        signal: startRequestAbortController.signal,
      }).finally(() => {
        window.clearTimeout(startRequestTimeout);
      });

      if (response.success && response.session_id) {
        const progressMirrorController = new AbortController();
        const progressMirrorTask = (async () => {
          const normalizePercent = (percent: number): number => {
            if (!Number.isFinite(percent)) {
              return 0;
            }
            const scaled = percent > 1 ? percent / 100 : percent;
            if (scaled < 0) {
              return 0;
            }
            if (scaled > 1) {
              return 1;
            }
            return scaled;
          };

          while (!progressMirrorController.signal.aborted) {
            try {
              const progressResponse = await fetchJSON<OntologyProgressResponse>(
                `${API_BASE}/api/ontology/progress/${response.session_id}`
              );
              if (progressResponse?.success) {
                const rawPercent =
                  typeof progressResponse.percent === "number"
                    ? progressResponse.percent
                    : 0;
                const normalizedPercent = normalizePercent(rawPercent);
                setProgress(normalizedPercent * 100);
                setProgressStep(progressResponse.step || t("ontologyGen.progress.processing"));
              }
            } catch {
              // SSE remains the primary completion signal; ignore mirror polling errors.
            }

            await new Promise((resolve) => setTimeout(resolve, 1000));
          }
        })();

        const tryRecoverCompletedReview = async (): Promise<boolean> => {
          // First recovery strategy: read the terminal payload from progress session.
          // This is the preferred source because it reflects the exact final run output.
          try {
            const progressResponse = await fetchJSON<OntologyProgressResponse>(
              `${API_BASE}/api/ontology/progress/${response.session_id}`
            );
            const terminalResult = progressResponse?.result;
            if (progressResponse?.success && terminalResult?.success && terminalResult?.data) {
              setResult({
                success: true,
                message: t("ontologyGen.success.openReview"),
              });
              if (onGenerationSuccess) {
                onGenerationSuccess(terminalResult.data, latestOntologyVersion);
              }
              return true;
            }
          } catch (progressRecoveryError) {
            console.warn("Ontology progress recovery probe failed:", progressRecoveryError);
          }

          // Fallback recovery strategy: load persisted ontology review data.
          try {
            const reviewResponse = await fetchJSON(`${API_BASE}/api/ontology/review`, {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
              },
              body: JSON.stringify({
                regest_id: regestId,
                version: latestOntologyVersion,
              }),
            });

            if (reviewResponse?.success) {
              setResult({
                success: true,
                message: t("ontologyGen.success.openReview"),
              });
              if (onGenerationSuccess && reviewResponse?.data) {
                onGenerationSuccess(reviewResponse.data, latestOntologyVersion);
              }
              return true;
            }
          } catch (recoveryError) {
            console.warn("Ontology review recovery probe failed:", recoveryError);
          }
          return false;
        };

        let pipelineResult;
        const tryWaitForLiveCompletion = async (): Promise<any | null> => {
          try {
            setProgressStep(t("ontologyGen.progress.waitLive"));
            const terminalEvent = await waitForWorkflowTerminalEvent<OntologyProgressResponse["result"]>({
              apiBase: API_BASE,
              sessionId: response.session_id,
              kind: "ontology",
              accessToken,
            });

            if (terminalEvent.event_id) {
              try {
                await fetchJSON(`${API_BASE}/api/workflow/events/ack`, {
                  method: "POST",
                  headers: {
                    "Content-Type": "application/json",
                  },
                  body: JSON.stringify({ event_id: terminalEvent.event_id }),
                });
              } catch (ackError) {
                console.warn("Failed to ack ontology workflow event:", ackError);
              }
            }

            return terminalEvent.payload || null;
          } catch (liveError) {
            console.warn(
              "Ontology live completion stream unavailable, falling back to polling:",
              liveError
            );
            return null;
          }
        };

        pipelineResult = await tryWaitForLiveCompletion();
        progressMirrorController.abort();
        await progressMirrorTask;
        if (!pipelineResult) {
        try {
          pipelineResult = await pollProgressUntilComplete<OntologyProgressResponse["result"]>({
            fetchProgress: () =>
              fetchJSON<OntologyProgressResponse>(`${API_BASE}/api/ontology/progress/${response.session_id}`),
            onProgress: (step, percent) => {
              setProgress(percent * 100);
              setProgressStep(step);
            },
            maxUnchangedRetries: 240,
          });
        } catch (pollError) {
          const pollMessage =
            pollError instanceof Error ? pollError.message.toLowerCase() : "";
          const isRecoverablePollingError =
            pollMessage.includes("stalled") ||
            pollMessage.includes("completed but no result payload");

          const isStalled =
            pollError instanceof Error &&
            pollError.message.toLowerCase().includes("stalled");
          if (isRecoverablePollingError && (await tryRecoverCompletedReview())) {
            return;
          }
          if (isStalled) {
            console.warn("Ontology polling stalled and review recovery failed.");
          }
          throw pollError;
        }
        }

        if (pipelineResult?.success && !pipelineResult.data) {
          const recovered = await tryRecoverCompletedReview();
          if (recovered) {
            return;
          }
        }

        if (pipelineResult?.success) {
          setResult({
            success: true,
            message: pipelineResult.message || t("ontologyGen.success.created"),
          });

          if (onGenerationSuccess && pipelineResult.data) {
            onGenerationSuccess(pipelineResult.data, latestOntologyVersion);
          }
        } else {
          setResult({
            success: false,
            message: pipelineResult?.message || t("ontologyGen.errors.pipelineFailed"),
          });
        }
        
      } else {
        setResult({
          success: false,
          message: response.message || t("ontologyGen.errors.startFailed"),
        });
      }

    } catch (err) {
      console.error("Error generating ontology:", err);
      const isAbortError =
        err instanceof Error &&
        (err.name === "AbortError" || err.message.toLowerCase().includes("aborted"));
      setResult({
        success: false,
        message: isAbortError
          ? t("ontologyGen.errors.startTimeout")
          : err instanceof Error
            ? err.message
            : t("ontologyGen.errors.unknown")
      });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleClose = () => {
    setResult(null);
    setUserPrompt(DEFAULT_ONTOLOGY_USER_PROMPT);
    setIsMinExampleVersionDirty(false);
    setMinExampleVersion(latestOntologyVersion || "");
    setIsGenerating(false);
    setContextMode("rag");
    setUseOnlyExistingOntologyTerms(false);
    setIncludeAnnotations(true);
    setContextCapabilities(null);
    setContextCapabilitiesError(null);
    setModelsError(null);
    onClose();
  };

  // reset on dialog close
  useEffect(() => {
    if (!isOpen) {
      setResult(null);
      setUserPrompt(DEFAULT_ONTOLOGY_USER_PROMPT);
      setIsMinExampleVersionDirty(false);
      setMinExampleVersion(latestOntologyVersion || "");
      setContextMode("rag");
      setUseOnlyExistingOntologyTerms(false);
      setIncludeAnnotations(true);
      setContextCapabilities(null);
      setContextCapabilitiesError(null);
      setModelsError(null);
    }
  }, [isOpen, latestOntologyVersion]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
      <div className="w-full max-w-2xl max-h-[90vh] flex flex-col rounded-lg bg-white shadow-lg">
        {/* Dialog Header */}
        <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
          <h2 className="text-lg font-semibold text-gray-800">
            {t("ontologyGen.title")}
          </h2>
          <button
            onClick={handleClose}
            className="rounded-md p-2 text-gray-400 hover:text-gray-500"
          >
            <XMarkIcon className="h-6 w-6" />
          </button>
        </div>

        {/* Dialog Content */}
        <div className="flex-1 overflow-y-auto px-6 py-4 space-y-6">
          {/* Explanation */}
          <div className="bg-blue-50 border border-blue-200 rounded-md p-4">
            <p className="text-sm text-blue-800">
              {t("ontologyGen.explanation")}
            </p>
          </div>

          {/* Validation Error */}
          {includeAnnotations && !currentAnnotationVersion && (
            <div className="bg-red-50 border border-red-200 rounded-md p-4">
              <p className="text-sm text-red-800 font-medium">
                {t("ontologyGen.validation.noAnnotationTitle")}
              </p>
              <p className="text-sm text-red-700 mt-1">
                {t("ontologyGen.validation.noAnnotationBody")}
              </p>
            </div>
          )}

          {/* Regest ID Display */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              {t("ontologyGen.regestId")}
            </label>
            <div className="px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-sm text-gray-900">
              {regestId}
            </div>
          </div>

          {/* Annotation Version Display (Read-only) */}
          {/* <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Annotation Version (basierend auf aktueller Ansicht)
            </label>
            <div className="px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-sm text-gray-900">
              {currentAnnotationVersion || "Keine Annotation verfügbar"}
            </div>
          </div> */}

          {/* Model Selection */}
          <div>
            <label htmlFor="model-select" className="block text-sm font-medium text-gray-700 mb-2">
              {t("ontologyGen.model")}
            </label>
            <div className="relative">
              <select
                id="model-select"
                value={selectedModel}
                onChange={(e) => setSelectedModel(e.target.value)}
                disabled={
                  isGenerating ||
                  !!result?.success ||
                  modelsLoading ||
                  modelOptions.length === 0
                }
                className="block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
              >
                {modelOptions.map((model) => (
                  <option key={model.input_name} value={model.input_name}>
                    {model.display_name}
                  </option>
                ))}
              </select>
            </div>
            {modelsLoading && (
              <p className="mt-1 text-xs text-gray-500">{t("ontologyGen.loadingModels")}</p>
            )}
            {!modelsLoading && modelsError && (
              <p className="mt-1 text-xs text-red-700">{modelsError}</p>
            )}
          </div>

          {/* Context Mode */}
          <div className="rounded-md border border-gray-200 p-3 bg-gray-50">
            <label className="flex items-center gap-2 text-sm font-medium text-gray-700">
              <input
                type="checkbox"
                checked={contextMode === "full_ontology"}
                onChange={(e) =>
                  setContextMode(e.target.checked ? "full_ontology" : "rag")
                }
                disabled={
                  isGenerating ||
                  !!result?.success ||
                  contextCapabilitiesLoading
                }
              />
              {t("ontologyGen.fullContextToggle")}
            </label>
            <p className="mt-1 text-xs text-gray-600">
              {t("ontologyGen.fullContextHint")}
            </p>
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

          <div className="rounded-md border border-gray-200 p-3 bg-gray-50">
            <label className="flex items-center gap-2 text-sm font-medium text-gray-700">
              <input
                type="checkbox"
                checked={includeAnnotations}
                onChange={(e) => setIncludeAnnotations(e.target.checked)}
                disabled={isGenerating || !!result?.success}
              />
              {t("ontologyGen.includeAnnotations")}
            </label>
            <p className="mt-1 text-xs text-gray-600">
              {t("ontologyGen.includeAnnotationsHint")}
            </p>
          </div>

          <div className="rounded-md border border-gray-200 p-3 bg-gray-50">
            <label className="flex items-center gap-2 text-sm font-medium text-gray-700">
              <input
                type="checkbox"
                checked={useOnlyExistingOntologyTerms}
                onChange={(e) => setUseOnlyExistingOntologyTerms(e.target.checked)}
                disabled={isGenerating || !!result?.success}
              />
              {t("ontologyGen.onlyExistingTerms")}
            </label>
            <p className="mt-1 text-xs text-gray-600">
              {t("ontologyGen.onlyExistingTermsHint")}
            </p>
          </div>

          {contextMode === "full_ontology" &&
            contextCapabilities &&
            (
              contextCapabilities.show_overflow_warning ||
              contextCapabilities.context_exceeded ||
              !contextCapabilities.can_use_full_ontology ||
              !!contextCapabilities.overflow_warning_message
            ) && (
              <div className="bg-amber-50 border border-amber-200 rounded-md p-3">
                {contextCapabilities.overflow_warning_message && (
                  <p className="text-xs text-amber-800">
                    {contextCapabilities.overflow_warning_message}
                  </p>
                )}
                {!contextCapabilities.can_use_full_ontology && (
                  <p className="text-xs text-amber-800 mt-1">
                    {t("ontologyGen.warningContextSize")}
                  </p>
                )}
              </div>
            )}

          {/* Ontology Version Selection */}
          <div className="grid grid-cols-2 gap-4">
            {/* Left side: Ontology Version */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                {t("ontologyGen.ontologyVersionLatest")}
              </label>
              <div className="px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-sm text-gray-900">
                {tagsLoading ? t("common.loading") : latestOntologyVersion || t("ontologyGen.noVersion")}
              </div>
              <p className="mt-1 text-xs text-gray-500">
                {t("ontologyGen.latestVersionHint")}
              </p>
            </div>

            {/* Right side: Min Version */}
            <div>
              <label htmlFor="min-version-input" className="block text-sm font-medium text-gray-700 mb-2">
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
                disabled={isGenerating || result?.success}
                placeholder={t("ontologyGen.minExamplePlaceholder")}
                className="block w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
              />
              <p className="mt-1 text-xs text-gray-500">
                {t("ontologyGen.minExampleHint")}
              </p>
            </div>
          </div>

          {/* User Prompt */}
          <div>
              <label htmlFor="user-prompt" className="block text-sm font-medium text-gray-700 mb-2">
                {t("ontologyGen.userPrompt")} <span className="text-red-500">*</span>
              </label>
            <textarea
              id="user-prompt"
              value={userPrompt}
              onChange={(e) => setUserPrompt(e.target.value)}
              disabled={isGenerating || result?.success}
              placeholder={t("ontologyGen.userPromptPlaceholder")}
              rows={6}
              className="block w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
            />
            <p className="mt-1 text-xs text-gray-500">
              {t("ontologyGen.userPromptHint")}
            </p>
          </div>

          {/* Progress Bar */}
          {isGenerating && !result && (
            <div className="mt-4">
              <div className="flex justify-between items-center mb-2">
                <div className="flex items-center gap-2">
                  {/* Spinning Loading Circle */}
                  <svg
                    className="animate-spin h-4 w-4 text-blue-600"
                    xmlns="http://www.w3.org/2000/svg"
                    fill="none"
                    viewBox="0 0 24 24"
                  >
                    <circle
                      className="opacity-25"
                      cx="12"
                      cy="12"
                      r="10"
                      stroke="currentColor"
                      strokeWidth="4"
                    />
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
              <div className="w-full bg-gray-200 rounded-full h-2">
                <div
                  className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
          )}

          {/* Result Display */}
          {result && (
            <div className={`p-4 rounded-md ${result.success ? 'bg-green-50 border border-green-200' : 'bg-red-50 border border-red-200'}`}>
              <p className={`text-sm font-medium ${result.success ? 'text-green-800' : 'text-red-800'}`}>
                {result.success ? t("ontologyGen.result.success") : t("ontologyGen.result.error")}
              </p>
              <p className={`mt-1 text-sm ${result.success ? 'text-green-700' : 'text-red-700'}`}>
                {result.message}
              </p>
            </div>
          )}
        </div>

        {/* Dialog Footer */}
        <div className="flex justify-end space-x-3 border-t border-gray-200 px-6 py-4">
          <button
            onClick={handleClose}
            disabled={isGenerating}
            className={`rounded-md border border-gray-300 px-4 py-2 text-sm font-medium ${
              isGenerating
                ? 'text-gray-400 bg-gray-100 cursor-not-allowed'
                : 'text-gray-700 bg-white hover:bg-gray-50'
            }`}
          >
            {result ? t("common.close") : t("common.cancel")}
          </button>
          {(!result || !result.success) && (
            <button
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
                  ? 'bg-gray-400 cursor-not-allowed'
                  : 'bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2'
              }`}
            >
              {isGenerating ? t("ontologyGen.generating") : t("ontologyGen.generate")}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export default OntologyGenerationDialog;
