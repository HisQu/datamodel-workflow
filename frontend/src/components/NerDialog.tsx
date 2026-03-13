import React, { useState, useEffect, useCallback } from "react";
import { XMarkIcon } from "@heroicons/react/24/outline";
import { useAuth } from "../auth/AuthContext";
import AnnotationReviewDialog from "./AnnotationReviewDialog";
import { WorkflowDialogState } from "../types/workflowTypes";
import { pollProgressUntilComplete } from "../utils/progressPolling";
import { waitForWorkflowTerminalEvent } from "../utils/workflowEvents";
import { ModelCatalogEntry, ModelCatalogResponse } from "../types/modelCatalog";
import { useTranslation } from "react-i18next";

const API_BASE = ["localhost", "127.0.0.1", "0.0.0.0"].includes(window.location.hostname) ? "http://localhost:8000" : "";

interface NERGenerationDialogProps {
  isOpen: boolean;
  onClose: () => void;
  regestId: string;
  currentGuidelineVersion?: string;
  headerText?: string;
  subentryTexts?: Record<string, string>;
  onDataUpdate?: () => Promise<void>;
  workflowState?: Extract<WorkflowDialogState, "ner-generate" | "ner-review">;
  reviewVersionFromUrl?: string;
  onWorkflowStateChange?: (
    nextState: Extract<WorkflowDialogState, "none" | "ner-generate" | "ner-review">,
    payload?: { reviewVersion?: string }
  ) => void;
}

interface GitHubTag {
  name: string;
  commit: string;
}

const NERGenerationDialog: React.FC<NERGenerationDialogProps> = ({
  isOpen,
  onClose,
  regestId,
  currentGuidelineVersion,
  headerText,
  subentryTexts,
  onDataUpdate,
  workflowState = "ner-generate",
  reviewVersionFromUrl = "",
  onWorkflowStateChange,
}) => {
  const { fetchJSON, accessToken } = useAuth();
  const { t } = useTranslation();
  
  const [selectedModel, setSelectedModel] = useState("");
  const [modelOptions, setModelOptions] = useState<ModelCatalogEntry[]>([]);
  const [modelsLoading, setModelsLoading] = useState(false);
  const [modelsError, setModelsError] = useState<string | null>(null);
  const [selectedGuidelineVersion, setSelectedGuidelineVersion] = useState("");
  const [minVersion, setMinVersion] = useState("");
  const [isMinVersionDirty, setIsMinVersionDirty] = useState(false);
  const [topN, setTopN] = useState(5);
  const [exampleLimit, setExampleLimit] = useState(10);
  
  const [tags, setTags] = useState<GitHubTag[]>([]);
  const [tagsLoading, setTagsLoading] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [result, setResult] = useState<{ success: boolean; message: string } | null>(null);

  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [generatedVersion, setGeneratedVersion] = useState<string>("");
  const isWorkflowStateControlled = typeof onWorkflowStateChange === "function";

  const [progress, setProgress] = useState(0);
  const [progressStep, setProgressStep] = useState("");


  // Set default guideline version when tags are loaded
  useEffect(() => {
    if (tags.length > 0 && !selectedGuidelineVersion) {
      if (currentGuidelineVersion) {
        const matchingTag = tags.find(tag => tag.name === `v${currentGuidelineVersion}`);
        setSelectedGuidelineVersion(matchingTag ? matchingTag.name : tags[0].name);
      } else {
        setSelectedGuidelineVersion(tags[0].name);
      }
    }
  }, [tags, currentGuidelineVersion, selectedGuidelineVersion]);

  const loadGitHubTags = useCallback(async () => {
    try {
      setTagsLoading(true);
      const data = await fetchJSON(`${API_BASE}/api/github_annotation/tags`);
      if (data.success) {
        setTags(data.tags);
      }
    } catch (err) {
      console.error("Error loading GitHub tags:", err);
    } finally {
      setTagsLoading(false);
    }
  }, [fetchJSON]);

  const loadModelCatalog = useCallback(async () => {
    try {
      setModelsLoading(true);
      setModelsError(null);
      const data = await fetchJSON<ModelCatalogResponse>(
        `${API_BASE}/api/models/catalog?use_case=ner`
      );
      const models = Array.isArray(data?.models) ? data.models : [];
      setModelOptions(models);

      if (models.length === 0) {
        setSelectedModel("");
        setModelsError(t("ner.errors.noModels"));
        return;
      }

      const requestedDefault = String(data?.default_model || "").trim();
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
        err instanceof Error ? err.message : t("ner.errors.modelsLoadFailed")
      );
    } finally {
      setModelsLoading(false);
    }
  }, [fetchJSON, t]);

  useEffect(() => {
    if (isOpen) {
      loadGitHubTags();
      void loadModelCatalog();
    }
  }, [isOpen, loadGitHubTags, loadModelCatalog]);

  useEffect(() => {
    if (selectedGuidelineVersion && !isMinVersionDirty) {
      const versionNumber = selectedGuidelineVersion.startsWith('v')
        ? selectedGuidelineVersion.substring(1)
        : selectedGuidelineVersion;
      setMinVersion(versionNumber);
    }
  }, [selectedGuidelineVersion, isMinVersionDirty]);

  useEffect(() => {
    if (!isOpen) {
      // Ensure stale review state cannot leak into the next dialog open.
      setReviewDialogOpen(false);
      setGeneratedVersion("");
      return;
    }

    if (workflowState === "ner-review") {
      const versionForReview = reviewVersionFromUrl || generatedVersion;
      if (versionForReview) {
        setGeneratedVersion(versionForReview);
      }
      setReviewDialogOpen(true);
    } else if (workflowState === "ner-generate") {
      // Always close review when we are in generate mode.
      // A stale review version can otherwise keep both dialogs open.
      setReviewDialogOpen(false);
    }
  }, [isOpen, workflowState, reviewVersionFromUrl, generatedVersion]);

  const shouldShowReviewDialog =
    reviewDialogOpen &&
    (!isWorkflowStateControlled || workflowState === "ner-review");

  const handleGenerate = async () => {
    if (!selectedModel) {
      setResult({
        success: false,
        message: t("ner.errors.modelRequired"),
      });
      return;
    }

    try {
      setIsGenerating(true);
      setResult(null);
      setProgress(0);
      setProgressStep(t("ner.progress.starting"));

      // Extract version number from tag (remove 'v' prefix)
      const versionNumber = selectedGuidelineVersion.startsWith('v') 
        ? selectedGuidelineVersion.substring(1) 
        : selectedGuidelineVersion;

      const requestBody = {
        model: selectedModel,
        guideline_version: versionNumber,
        regest_ids: [regestId],
        min_version: minVersion || undefined,
        top_n: topN,
        example_limit: exampleLimit
      };

      console.log("Sending NER request:", requestBody);

      const response = await fetchJSON(`${API_BASE}/api/ner/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody),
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
              const progressResponse = await fetchJSON<{
                success: boolean;
                step?: string;
                percent?: number;
              }>(`${API_BASE}/api/ner/progress/${response.session_id}`);

              if (progressResponse?.success) {
                const rawPercent =
                  typeof progressResponse.percent === "number"
                    ? progressResponse.percent
                    : 0;
                const normalizedPercent = normalizePercent(rawPercent);
                setProgress(normalizedPercent * 100);
                setProgressStep(progressResponse.step || t("ner.progress.processing"));
              }
            } catch {
              // SSE remains the primary completion signal; ignore mirror polling errors.
            }

            await new Promise((resolve) => setTimeout(resolve, 1000));
          }
        })();

        const tryRecoverCompletedReview = async (): Promise<boolean> => {
          try {
            const reviewResponse = await fetchJSON(`${API_BASE}/api/ner/review`, {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
              },
              body: JSON.stringify({
                regest_id: regestId,
                version: versionNumber,
              }),
            });

            if (reviewResponse?.success) {
              setResult({
                success: true,
                message: t("ner.progress.completedOpenReview"),
              });
              setGeneratedVersion(versionNumber);
              setReviewDialogOpen(true);
              onWorkflowStateChange?.("ner-review", { reviewVersion: versionNumber });
              return true;
            }
          } catch (recoveryError) {
            console.warn("NER review recovery probe failed:", recoveryError);
          }
          return false;
        };

        let pipelineResult: any;
        const tryWaitForLiveCompletion = async (): Promise<any | null> => {
          try {
            setProgressStep(t("ner.progress.waitLive"));
            const terminalEvent = await waitForWorkflowTerminalEvent<any>({
              apiBase: API_BASE,
              sessionId: response.session_id,
              kind: "ner",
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
                console.warn("Failed to ack NER workflow event:", ackError);
              }
            }

            return terminalEvent.payload || null;
          } catch (liveError) {
            console.warn("NER live completion stream unavailable, falling back to polling:", liveError);
            return null;
          }
        };

        pipelineResult = await tryWaitForLiveCompletion();
        progressMirrorController.abort();
        await progressMirrorTask;
        if (!pipelineResult) {
        try {
          pipelineResult = await pollProgressUntilComplete({
            fetchProgress: () =>
              fetchJSON(`${API_BASE}/api/ner/progress/${response.session_id}`),
            onProgress: (step, percent) => {
              setProgress(percent * 100);
              setProgressStep(step);
            },
            maxUnchangedRetries: 120,
          });
        } catch (pollError) {
          const pollMessage =
            pollError instanceof Error ? pollError.message.toLowerCase() : "";
          const shouldAttemptRecovery =
            pollMessage.includes("stalled") ||
            pollMessage.includes("session lost") ||
            pollMessage.includes("expired") ||
            pollMessage.includes("completed but no result");

          if (shouldAttemptRecovery && (await tryRecoverCompletedReview())) {
            return;
          }
          throw pollError;
        }
        }
        
        if (pipelineResult.success) {
          setResult({
            success: true,
            message: pipelineResult.message || t("ner.success.generationDone"),
          });
          setGeneratedVersion(versionNumber);
          setReviewDialogOpen(true);
          onWorkflowStateChange?.("ner-review", { reviewVersion: versionNumber });
        } else {
          setResult({
            success: false,
            message: pipelineResult.message || t("ner.errors.pipelineFailed"),
          });
        }
        
      } else {
        setResult({
          success: false,
          message: response.message || t("ner.errors.startFailed"),
        });
      }

    } catch (err) {
      console.error("Error generating annotations:", err);
      setResult({
        success: false,
        message: err instanceof Error ? err.message : t("ner.errors.generationFailed"),
      });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleReviewDialogClose = () => {
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setResult(null);
    onWorkflowStateChange?.("ner-generate");
  };

  const handleReviewDialogRetry = () => {
    // Reset form to allow another generation attempt
    setResult(null);
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setIsGenerating(false);
    onWorkflowStateChange?.("ner-generate");
  };

  const handleReviewDialogSuccess = () => {
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setResult(null);
    onWorkflowStateChange?.("none");
    onClose();
    if (onDataUpdate) {
      void onDataUpdate();
    }
  };

  const handleClose = () => {
    setResult(null);
    setReviewDialogOpen(false);
    setGeneratedVersion("");
    setModelsError(null);
    setIsMinVersionDirty(false);
    if (selectedGuidelineVersion) {
      const versionNumber = selectedGuidelineVersion.startsWith('v')
        ? selectedGuidelineVersion.substring(1)
        : selectedGuidelineVersion;
      setMinVersion(versionNumber);
    } else {
      setMinVersion("");
    }
    onWorkflowStateChange?.("none");
    onClose();
  };

  if (!isOpen) return null;

  return (
    <>
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
        <div className="w-full max-w-2xl max-h-[90vh] flex flex-col rounded-lg bg-white shadow-lg">
          {/* Dialog Header */}
          <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
            <h2 className="text-lg font-semibold text-gray-800">
              {t("ner.title")}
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
            {/* Regest ID Display */}
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                {t("ner.regestId")}
              </label>
              <div className="px-3 py-2 border border-gray-300 rounded-md bg-gray-50 text-sm text-gray-900">
                {regestId}
              </div>
            </div>

            {/* Model Selection */}
            <div>
              <label htmlFor="model-select" className="block text-sm font-medium text-gray-700 mb-2">
                {t("ner.model")}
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
                <p className="mt-1 text-xs text-gray-500">{t("ner.loadingModels")}</p>
              )}
              {!modelsLoading && modelsError && (
                <p className="mt-1 text-xs text-red-700">{modelsError}</p>
              )}
            </div>

            {/* Guideline Version Selection */}
            <div>
              <label htmlFor="guideline-select" className="block text-sm font-medium text-gray-700 mb-2">
                {t("ner.guidelineVersion")}
              </label>
              <div className="relative">
                <select
                  id="guideline-select"
                  value={selectedGuidelineVersion}
                  onChange={(e) => setSelectedGuidelineVersion(e.target.value)}
                  disabled={tagsLoading || tags.length === 0 || isGenerating || result?.success}
                  className="block w-full rounded-md border-gray-300 py-2 pl-3 pr-10 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
                >
                  <option value="">{t("ner.chooseVersion")}</option>
                  {tags.map((tag) => (
                    <option key={tag.name} value={tag.name}>
                      {tag.name.substring(1)}
                    </option>
                  ))}
                </select>
              </div>
              {tagsLoading && (
                <p className="mt-1 text-xs text-gray-500">{t("ner.loadingVersions")}</p>
              )}
            </div>

            {/* Advanced Settings */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label htmlFor="min-version" className="block text-sm font-medium text-gray-700 mb-1">
                  {t("ner.minVersionOptional")}
                </label>
                <input
                  id="min-version"
                  type="text"
                  value={minVersion}
                  onChange={(e) => {
                    setMinVersion(e.target.value);
                    setIsMinVersionDirty(true);
                  }}
                  disabled={isGenerating || result?.success}
                  placeholder={t("ner.minVersionExample")}
                  className="block w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
                />
              </div>

              <div>
                <label htmlFor="top-n" className="block text-sm font-medium text-gray-700 mb-1">
                  {t("ner.topNExamples")}
                </label>
                <input
                  id="top-n"
                  type="number"
                  min="1"
                  max="20"
                  value={topN}
                  onChange={(e) => setTopN(parseInt(e.target.value) || 5)}
                  disabled={isGenerating || result?.success}
                  className="block w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
                />
              </div>

              <div>
                <label htmlFor="example-limit" className="block text-sm font-medium text-gray-700 mb-1">
                  {t("ner.exampleLimit")}
                </label>
                <input
                  id="example-limit"
                  type="number"
                  min="1"
                  max="100"
                  value={exampleLimit}
                  onChange={(e) => setExampleLimit(parseInt(e.target.value) || 10)}
                  disabled={isGenerating || result?.success}
                  className="block w-full rounded-md border-gray-300 py-2 px-3 text-sm focus:border-indigo-500 focus:ring-indigo-500 disabled:bg-gray-100 disabled:cursor-not-allowed"
                />
              </div>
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
                      {progressStep || t("ner.progress.starting")}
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
                  {result.success ? t("ner.result.success") : t("ner.result.error")}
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
            {!result && (
              <button
                onClick={handleGenerate}
                disabled={
                  isGenerating ||
                  !selectedModel ||
                  !selectedGuidelineVersion ||
                  tagsLoading
                }
                className={`rounded-md px-4 py-2 text-sm font-medium text-white ${
                  isGenerating || !selectedModel || !selectedGuidelineVersion || tagsLoading
                    ? 'bg-gray-400 cursor-not-allowed'
                    : 'bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2'
                }`}
              >
                {isGenerating ? t("ner.generating") : t("ner.generate")}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Review Dialog */}
      <AnnotationReviewDialog
        isOpen={shouldShowReviewDialog}
        onClose={handleReviewDialogClose}
        regestId={regestId}
        guideline_version={generatedVersion}
        onRetry={handleReviewDialogRetry}
        onSuccess={handleReviewDialogSuccess}
        headerText={headerText}
        subentryTexts={subentryTexts}
      />
    </>
  );
};

export default NERGenerationDialog;
